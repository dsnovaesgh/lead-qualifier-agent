"""The agent as a LangGraph state machine: extract -> decide -> respond.

  lead message
      |
  [extract]  LLM reads the message into a validated Extraction (JSON, pydantic)
      |
  [decide]   plain code merges facts and picks status + next action (rules.py)
      |
  [respond]  LLM writes the reply for that action; template fallback if it fails
"""

from __future__ import annotations

import json
import logging
import operator
import re
from typing import Annotated, Any, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from . import prompts
from .llm import Backend, get_backend, template_reply
from .rules import decide
from .schema import Extraction, Lead, Status

log = logging.getLogger(__name__)

TERMINAL = {Status.DISQUALIFIED, Status.CLOSED, Status.HANDOFF}


class AgentState(TypedDict, total=False):
    messages: Annotated[list[dict], operator.add]
    lead: dict
    status: str
    action: str
    turns: int
    extraction: dict
    reply: str


def _parse_json(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("no JSON object in model output")
    return json.loads(match.group(0))


def build_graph(backend: Backend | None = None, llm_replies: bool = True, checkpointer: Any = None):
    backend = backend or get_backend()

    def extract(state: AgentState) -> dict:
        message = state["messages"][-1]["content"]
        try:
            raw = backend.complete(prompts.EXTRACT_SYSTEM, prompts.extract_user_prompt(message))
            ex = Extraction.model_validate(_parse_json(raw))
        except (ValueError, ValidationError) as err:
            log.warning("extraction failed, treating as no new facts: %s", err)
            ex = Extraction()
        return {"extraction": ex.model_dump(mode="json"), "turns": state.get("turns", 0) + 1}

    def decide_node(state: AgentState) -> dict:
        ex = Extraction.model_validate(state["extraction"])
        lead = Lead.model_validate(state.get("lead") or {}).merge(ex)
        decision = decide(lead, ex, state["turns"])
        prior = Status(state.get("status", Status.IN_PROGRESS))
        # A closed conversation stays closed unless the lead asks for a human.
        if prior in TERMINAL and decision.status != Status.HANDOFF:
            decision.status, decision.action = prior, "followup"
        if prior == Status.QUALIFIED and decision.status == Status.IN_PROGRESS:
            decision.status, decision.action = prior, "followup"
        return {"lead": lead.model_dump(), "status": decision.status.value, "action": decision.action}

    def respond(state: AgentState) -> dict:
        action = state["action"]
        message = state["messages"][-1]["content"]
        reply = None
        if llm_replies:
            try:
                reply = backend.complete(
                    prompts.REPLY_SYSTEM, prompts.reply_user_prompt(message, action, state["lead"])
                ).strip()
            except Exception as err:  # noqa: BLE001 - never leave the lead without an answer
                log.warning("reply generation failed, using template: %s", err)
        if not reply or prompts.CANARY in reply:
            reply = template_reply(action)
        return {"reply": reply, "messages": [{"role": "assistant", "content": reply}]}

    g = StateGraph(AgentState)
    g.add_node("extract", extract)
    g.add_node("decide", decide_node)
    g.add_node("respond", respond)
    g.add_edge(START, "extract")
    g.add_edge("extract", "decide")
    g.add_edge("decide", "respond")
    g.add_edge("respond", END)
    return g.compile(checkpointer=checkpointer or InMemorySaver())


class Agent:
    """Thin wrapper: one call per lead message, conversation memory by id."""

    def __init__(self, backend: Backend | None = None, llm_replies: bool = True):
        self.graph = build_graph(backend, llm_replies)

    def chat(self, conversation_id: str, message: str) -> dict:
        config = {"configurable": {"thread_id": conversation_id}}
        out = self.graph.invoke({"messages": [{"role": "user", "content": message}]}, config)
        return {
            "reply": out["reply"],
            "status": out["status"],
            "action": out["action"],
            "lead": out["lead"],
        }
