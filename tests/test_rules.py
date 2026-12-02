from leadqual.rules import decide
from leadqual.schema import Extraction, Intent, Lead, Status


def lead(**kw):
    return Lead(**kw)


def test_asks_first_missing_field_in_order():
    d = decide(lead(), Extraction(), turns=1)
    assert d.status == Status.IN_PROGRESS and d.action == "ask:city"
    d = decide(lead(city="Goiânia"), Extraction(), turns=1)
    assert d.action == "ask:property_owner"


def test_qualifies_when_all_required_fields_fit():
    d = decide(lead(city="goiania", property_owner=True, monthly_bill_brl=450), Extraction(), turns=3)
    assert d.status == Status.QUALIFIED and d.action == "book_visit"


def test_disqualifiers():
    assert decide(lead(city="São Paulo"), Extraction(), 1).reason == "outside_area"
    assert decide(lead(property_owner=False), Extraction(), 1).reason == "renter"
    assert decide(lead(monthly_bill_brl=120), Extraction(), 1).reason == "low_bill"


def test_human_request_wins_over_everything():
    d = decide(lead(city="Goiânia"), Extraction(intent=Intent.WANTS_HUMAN), 1)
    assert d.status == Status.HANDOFF


def test_stuck_conversation_goes_to_human():
    d = decide(lead(), Extraction(), turns=8)
    assert d.status == Status.HANDOFF and d.reason == "too_many_turns"


def test_city_alias_is_not_out_of_area():
    merged = lead().merge(Extraction(city="Aparecida"))
    assert merged.city == "Aparecida de Goiânia"
    assert decide(merged, Extraction(), 1).status == Status.IN_PROGRESS


def test_merge_never_erases_known_facts():
    merged = lead(city="Anápolis").merge(Extraction(monthly_bill_brl=500))
    assert merged.city == "Anápolis" and merged.monthly_bill_brl == 500
