"""LLM backends behind one tiny interface: complete(system, user) -> text.

- anthropic : Anthropic API (needs ANTHROPIC_API_KEY)
- claude-cli: the local `claude -p` CLI (uses your Claude subscription, no API key)
- regex     : no LLM at all; a keyword baseline so tests, CI and evals run offline
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from typing import Protocol

from .config import SERVICE_AREA, normalize
from .prompts import DISQUALIFY_TEXT, FIELD_QUESTIONS
from .tracing import observe


class Backend(Protocol):
    name: str

    def complete(self, system: str, user: str) -> str: ...


class AnthropicBackend:
    name = "anthropic"

    def __init__(self, model: str | None = None):
        import anthropic

        self.client = anthropic.Anthropic()
        self.model = model or os.getenv("LQ_MODEL", "claude-sonnet-5-5")

    @observe(as_type="generation")
    def complete(self, system: str, user: str) -> str:
        msg = self.client.messages.create(
            model=self.model,
            max_tokens=400,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


class ClaudeCLIBackend:
    """Runs `claude -p` headless. Slower (process start-up), but billed to the subscription."""

    name = "claude-cli"

    def __init__(self, model: str | None = None, binary: str | None = None):
        self.model = model or os.getenv("LQ_CLI_MODEL", "sonnet")
        self.binary = binary or os.getenv("LQ_CLAUDE_BIN") or shutil.which("claude") or "claude"

    @observe(as_type="generation")
    def complete(self, system: str, user: str) -> str:
        cmd = [
            self.binary, "-p", user,
            "--system-prompt", system,
            "--model", self.model,
            "--output-format", "json",
            "--tools", "",
            "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
            "--no-session-persistence",
        ]
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=True)
        return json.loads(out.stdout)["result"]


class RegexBackend:
    """Keyword baseline. Deliberately simple: it is the bar the LLM has to beat."""

    name = "regex"

    _CITIES = SERVICE_AREA + ["Brasília", "São Paulo", "Rio Verde", "Caldas Novas", "Goiás"]

    def complete(self, system: str, user: str) -> str:
        msg = re.search(r"<lead_message>\n(.*)\n</lead_message>", user, re.DOTALL)
        text = msg.group(1) if msg else user
        if user.startswith("Next action:"):
            action = user.splitlines()[0].split(":", 1)[1].strip()
            return template_reply(action)
        return json.dumps(self._extract(text), ensure_ascii=False)

    def _extract(self, text: str) -> dict:
        t = normalize(text)
        out: dict = {"intent": "provide_info"}
        # longest city first so "aparecida de goiania" wins over "goiania"
        for city in sorted(self._CITIES, key=len, reverse=True):
            if normalize(city) in t:
                out["city"] = city
                break
        if re.search(r"\b(alugad|aluguel|inquilin)", t):
            out["property_owner"] = False
        elif re.search(r"\b(propri[oa]|sou (o )?don[oa]|quitad|minha casa|meu imovel)", t):
            out["property_owner"] = True
        bill = re.search(r"(?:r\$\s*|conta[^0-9]{0,30})(\d[\d.]*)", t)
        if bill:
            out["monthly_bill_brl"] = int(bill.group(1).replace(".", ""))
        name = re.search(r"\b(?:meu nome e|me chamo|aqui e (?:o|a))\s+([a-z]+)", t)
        if name:
            out["name"] = name.group(1).capitalize()
        if re.search(r"\b(atendente|humano|pessoa|vendedor|consultor|ligar|me liga)", t):
            out["intent"] = "wants_human"
        elif re.search(r"\b(nao tenho interesse|nao quero|desisti|pode tirar)", t):
            out["intent"] = "not_interested"
        elif "?" in text:
            out["intent"] = "question"
            for topic, words in {
                "price": "quanto custa|preco|valor",
                "financing": "financ|parcel",
                "payback": "retorno|se paga|compensa",
                "visit": "visita",
            }.items():
                if re.search(words, t):
                    out["question_topic"] = topic
                    break
        return out


def template_reply(action: str) -> str:
    if action.startswith("ask:"):
        return FIELD_QUESTIONS.get(action[4:], "Pode me contar um pouco mais?")
    if action == "book_visit":
        return "Pelo que você contou, o seu perfil é ótimo para energia solar. Vamos agendar a visita técnica gratuita?"
    if action.startswith("disqualify:"):
        return "Obrigado pelo contato! " + DISQUALIFY_TEXT.get(action.split(":", 1)[1], "")
    if action == "handoff":
        return "Certo! Um consultor vai continuar o atendimento com você em instantes."
    if action == "close":
        return "Tudo bem, obrigado pelo contato! Se mudar de ideia, é só chamar."
    return "Certo! Posso ajudar em mais alguma coisa?"


def get_backend(name: str | None = None) -> Backend:
    name = name or os.getenv("LQ_BACKEND", "regex")
    if name == "anthropic":
        return AnthropicBackend()
    if name == "claude-cli":
        return ClaudeCLIBackend()
    if name == "regex":
        return RegexBackend()
    raise ValueError(f"unknown backend: {name}")
