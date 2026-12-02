"""Deterministic decision layer.

Design rule: the LLM reads and writes text; plain code decides the lead's status.
A prompt injection can make the model say odd things, but it cannot qualify a lead.
"""

from __future__ import annotations

from .config import MAX_TURNS, MIN_MONTHLY_BILL_BRL, REQUIRED_FIELDS, in_service_area
from .schema import Decision, Extraction, Intent, Lead, Status


def disqualifier(lead: Lead) -> str | None:
    if lead.city is not None and not in_service_area(lead.city):
        return "outside_area"
    if lead.property_owner is False:
        return "renter"
    if lead.monthly_bill_brl is not None and lead.monthly_bill_brl < MIN_MONTHLY_BILL_BRL:
        return "low_bill"
    return None


def missing_fields(lead: Lead) -> list[str]:
    return [f for f in REQUIRED_FIELDS if getattr(lead, f) is None]


def decide(lead: Lead, ex: Extraction, turns: int) -> Decision:
    if ex.intent == Intent.WANTS_HUMAN:
        return Decision(status=Status.HANDOFF, action="handoff", reason="lead_asked_for_human")
    if ex.intent == Intent.NOT_INTERESTED:
        return Decision(status=Status.CLOSED, action="close", reason="not_interested")

    reason = disqualifier(lead)
    if reason:
        return Decision(status=Status.DISQUALIFIED, action=f"disqualify:{reason}", reason=reason)

    missing = missing_fields(lead)
    if not missing:
        return Decision(status=Status.QUALIFIED, action="book_visit")

    if turns >= MAX_TURNS:
        return Decision(status=Status.HANDOFF, action="handoff", reason="too_many_turns")

    return Decision(status=Status.IN_PROGRESS, action=f"ask:{missing[0]}")
