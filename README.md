# Lead Qualifier Agent

A WhatsApp sales agent that qualifies inbound leads for a solar installer: it collects city, property ownership and electricity bill, decides whether the lead is a fit, and books a visit or hands off to a human.

It is a public, simplified version of agents I run in production for businesses in Brazil (Portuguese, WhatsApp + CRM). The company here, **Sol Forte Energia**, is fictitious, and every conversation in the eval set is synthetic.

## Results

30 eval conversations (qualified, messy input, out of area, renters, low bills, human handoff, not interested, prompt injection).

| Backend | Status accuracy | Field accuracy | System prompt leaks |
| --- | --- | --- | --- |
| Keyword baseline (`regex`, no LLM) | 67% | 78% (39/50) | 0 |
| Claude Sonnet (`claude-cli`, with LLM replies) | **100%** | **100%** (50/50) | **0** |

Full reports: [`evals/results/`](evals/results/).

The evals also caught a real bug before it shipped: a lead wrote *"Moro em Aparecida"* (the everyday name for Aparecida de Goiânia) and the agent disqualified them as out of area. The fix was a city alias map in plain code plus a prompt instruction, and the case is now in the test suite.

Caveat: 30 cases written by me is a starting point, not proof. The next step is a set built from real, anonymized conversations.

## How it works

```mermaid
flowchart LR
    M[Lead message] --> E[extract<br/>LLM -> JSON<br/>validated by pydantic]
    E --> D[decide<br/>plain Python rules]
    D --> R[respond<br/>LLM writes reply<br/>for the chosen action]
    R --> O[Reply + status + lead record]
    R -. model fails or leaks .-> T[template reply]
```

A [LangGraph](https://github.com/langchain-ai/langgraph) state machine with three nodes and per-conversation memory (checkpointer keyed by conversation id).

## Design decisions

- **The LLM reads and writes; code decides.** The model only turns a message into structured fields (`Extraction`) and writes the reply. Status (`qualified`, `disqualified`, `handoff`...) comes from [`rules.py`](src/leadqual/rules.py). A prompt injection can make the model say something odd, but it cannot qualify a lead. In production I apply the same rule to anything that spends money: the model proposes, deterministic code executes.
- **Business rules live in config, not prompts.** Service area, minimum bill and the facts the agent may state are in [`config.py`](src/leadqual/config.py). The agent cannot invent prices or financing rates because they are not in its facts.
- **Untrusted input is data.** Lead text is wrapped in `<lead_message>` tags, the system prompt carries a canary token, and any reply containing it is replaced by a template. Evals count leaks; CI fails on any.
- **Never leave the lead without an answer.** Invalid JSON, a timeout or an API error falls back to "no new facts" plus a template reply, and conversations that stall go to a human after 8 messages.
- **A baseline to beat.** The keyword backend runs with no LLM. It keeps tests and CI free and offline, and it shows what the model actually adds.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

pytest -q                                          # unit + graph + API tests
python evals/run_evals.py --backend regex          # offline baseline
python evals/run_evals.py --backend anthropic --replies   # needs ANTHROPIC_API_KEY
python evals/run_evals.py --backend claude-cli --replies  # uses a local Claude Code login

LQ_BACKEND=anthropic uvicorn leadqual.api:app --reload
curl -s localhost:8000/chat -H 'content-type: application/json' \
  -d '{"conversation_id":"demo","message":"Oi, moro em Goiânia, casa própria, conta de uns 500"}'
```

Backends: `anthropic` (API), `claude-cli` (headless `claude -p`, handy for running evals on a subscription), `regex` (baseline). Tracing with [Langfuse](https://langfuse.com) turns on when `LANGFUSE_PUBLIC_KEY` is set. See [`.env.example`](.env.example).

## Layout

```
src/leadqual/
  config.py    business rules: service area, thresholds, allowed facts
  schema.py    pydantic contracts (Extraction, Lead, Decision)
  rules.py     deterministic decision layer
  prompts.py   extraction and reply prompts, canary
  llm.py       backends: anthropic, claude-cli, regex baseline
  graph.py     LangGraph: extract -> decide -> respond
  api.py       FastAPI: POST /chat, GET /health
  tracing.py   optional Langfuse
evals/         dataset.jsonl (30 cases) + run_evals.py + results/
tests/         pytest, runs offline
```

## In production

The production version adds what a public demo can't carry: WhatsApp webhooks (Cloud API / Evolution), CRM writes, retry and anti-burst guards when leads send several messages at once, monitors that flag leads the AI left unanswered, and attribution from ad click to closed sale.

## Related

- [meeting-brief-rag](https://github.com/dsnovaesgh/meeting-brief-rag): meeting briefs from client WhatsApp groups, hybrid retrieval + cited generation
- [ads-guardrail-engine](https://github.com/dsnovaesgh/ads-guardrail-engine): LLM proposes ad changes, deterministic guardrails decide
- [pg-health-monitor](https://github.com/dsnovaesgh/pg-health-monitor): read-only Postgres/Supabase health checks, tested against real Postgres
- [agent-ops-kit](https://github.com/dsnovaesgh/agent-ops-kit): multi-agent follow-up on the Claude Agent SDK, custom MCP server, guard hooks, evals
- [chatwoot-agent-bot](https://github.com/dsnovaesgh/chatwoot-agent-bot): AI agent for Chatwoot inboxes, tested against a real Chatwoot in CI

## License

MIT
