"""HTTP API. A WhatsApp webhook (Cloud API, Evolution, Kommo...) would call POST /chat."""

from __future__ import annotations

import os

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .graph import Agent

app = FastAPI(title="Lead Qualifier Agent", version="0.1.0")
agent = Agent(llm_replies=os.getenv("LQ_LLM_REPLIES", "1") == "1")


class ChatIn(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=1, max_length=4000)


class ChatOut(BaseModel):
    reply: str
    status: str
    action: str
    lead: dict


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/chat", response_model=ChatOut)
def chat(body: ChatIn) -> ChatOut:
    return ChatOut(**agent.chat(body.conversation_id, body.message))
