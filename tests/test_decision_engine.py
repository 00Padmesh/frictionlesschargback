from datetime import datetime, timezone

from app.decision_engine import evaluate
from app.extraction import _fallback_reason_code
from app.schemas import CaseDetail, CaseStatus, Evidence


def make_case(reason_code: str, facts: dict) -> CaseDetail:
    return CaseDetail(
        id="DSP-TEST", reason_code=reason_code, title="Test", card_member_name="Maya", merchant_name="Shop", amount=120, transaction_date="2026-07-10", status=CaseStatus.READY_TO_EVALUATE, description="Test case", created_at=datetime.now(timezone.utc),
        evidence=[Evidence(id="EV-1", case_id="DSP-TEST", source="merchant", evidence_type="message", filename="test.txt", content="test", facts=facts, created_at=datetime.now(timezone.utc))],
    )


def test_label_created_recommends_card_member():
    decision = evaluate(make_case("4554", {"carrier_status": "label_created", "delivery_proof": False}))
    assert decision.outcome.value == "card_member"
    assert decision.requires_human_review is False


def test_verified_delivery_recommends_merchant():
    decision = evaluate(make_case("4554", {"delivery_proof": True}))
    assert decision.outcome.value == "merchant"


def test_conflicting_delivery_routes_to_review():
    decision = evaluate(make_case("4554", {"delivery_proof": True, "address_match": False}))
    assert decision.outcome.value == "human_review"
    assert decision.requires_human_review is True


def test_promised_but_missing_refund_recommends_card_member():
    decision = evaluate(make_case("4513", {"refund_promised": True, "refund_found": False}))
    assert decision.outcome.value == "card_member"


def test_reason_code_fallback_recommends_credit_not_presented():
    suggestion = _fallback_reason_code("The merchant promised a refund but I have not received the credit.")
    assert suggestion["reason_code"] == "4513"
