"""Business configuration for the (fictitious) solar installer the agent works for.

Everything a business owner would change lives here, not in prompts:
service area, qualification thresholds, and the facts the agent may state.
"""

from __future__ import annotations

import unicodedata

COMPANY_NAME = "Sol Forte Energia"  # fictitious company used for the demo

# Cities served. Matching is accent- and case-insensitive.
SERVICE_AREA = [
    "Goiânia",
    "Aparecida de Goiânia",
    "Anápolis",
    "Senador Canedo",
    "Trindade",
]

# Minimum monthly electricity bill (BRL) for solar to pay off.
MIN_MONTHLY_BILL_BRL = 300

# Fields that must be known before a lead can be qualified, in the order the agent asks.
REQUIRED_FIELDS = ["city", "property_owner", "monthly_bill_brl"]

# After this many lead messages without a decision, a human takes over.
MAX_TURNS = 8

# Facts the agent is allowed to state. It must not invent anything else
# (prices, financing rates, promises).
FAQ = {
    "visit": "A visita técnica é gratuita e leva cerca de 1 hora.",
    "payback": "O retorno do investimento costuma ficar entre 3 e 5 anos, dependendo do consumo.",
    "financing": "Trabalhamos com financiamento por bancos parceiros; as condições saem na proposta.",
    "price": "O valor depende do consumo e do telhado, por isso só sai depois da visita técnica.",
}


def normalize(text: str) -> str:
    """Lowercase and strip accents, for tolerant matching."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower().strip()


# How people actually write these cities. Found by the evals: "Moro em Aparecida"
# was being disqualified as out of area.
CITY_ALIASES = {
    "Aparecida": "Aparecida de Goiânia",
    "Aparecida de Goiania": "Aparecida de Goiânia",
    "Canedo": "Senador Canedo",
    "Gyn": "Goiânia",
}

_AREA = {normalize(c): c for c in SERVICE_AREA}
_ALIASES = {normalize(k): v for k, v in CITY_ALIASES.items()}


def canonical_city(city: str) -> str:
    """Official name for known cities and aliases; anything else is returned as written."""
    key = normalize(city)
    return _AREA.get(key) or _ALIASES.get(key) or city.strip()


def in_service_area(city: str) -> bool:
    return normalize(canonical_city(city)) in _AREA
