from datetime import datetime, timezone

from app.schemas import CaseDetail, Decision, Outcome


def _all_facts(case: CaseDetail) -> dict:
    facts: dict = {}
    for item in case.evidence:
        facts.update(item.facts)
    return facts


def evaluate(case: CaseDetail) -> Decision:
    facts = _all_facts(case)
    rationale: list[str] = []
    missing: list[str] = []
    contradictions: list[str] = []
    outcome = Outcome.HUMAN_REVIEW
    confidence = 55

    if case.reason_code == "4554":
        if facts.get("delivery_proof") and facts.get("address_match") is False:
            contradictions.append("Delivery evidence does not match the card member address.")
            missing.append("Verified proof of delivery matching the order address")
        elif facts.get("delivery_proof"):
            outcome, confidence = Outcome.MERCHANT, 90
            rationale.append("Merchant supplied verified evidence that the order was delivered.")
        elif facts.get("carrier_status") == "label_created":
            outcome, confidence = Outcome.CARD_MEMBER, 88
            rationale.append("A shipping label proves preparation, not carrier acceptance or delivery.")
            rationale.append("No verified proof of delivery was supplied.")
        else:
            missing.append("Carrier acceptance, delivery confirmation, or a refund record")

    elif case.reason_code == "4513":
        if facts.get("refund_found") is True:
            outcome, confidence = Outcome.MERCHANT, 92
            rationale.append("A matching refund record was found.")
        elif facts.get("refund_promised") and facts.get("refund_found") is False:
            outcome, confidence = Outcome.CARD_MEMBER, 89
            rationale.append("Merchant evidence acknowledges the refund, but the refund ledger has no matching credit.")
        else:
            missing.append("Refund ledger record or merchant acknowledgement of the credit")

    elif case.reason_code == "4512":
        if facts.get("duplicate_charge") is True and not facts.get("separate_orders"):
            outcome, confidence = Outcome.CARD_MEMBER, 85
            rationale.append("Evidence indicates the same transaction was processed more than once.")
        elif facts.get("separate_orders"):
            outcome, confidence = Outcome.MERCHANT, 85
            rationale.append("Merchant evidence links each charge to a distinct order.")
        else:
            missing.append("Matching transaction records or evidence of distinct orders")

    elif case.reason_code == "4553":
        if facts.get("return_proof") and not facts.get("refund_found"):
            outcome, confidence = Outcome.CARD_MEMBER, 75
            rationale.append("Return evidence is present but no refund was found.")
        else:
            missing.append("Product-condition evidence, return proof, or a merchant remedy record")

    requires_review = outcome == Outcome.HUMAN_REVIEW or bool(contradictions)
    if requires_review:
        outcome, confidence = Outcome.HUMAN_REVIEW, min(confidence, 60)
        rationale.append("The available evidence is incomplete or conflicting, so a specialist should review the case.")
    summary = {
        Outcome.CARD_MEMBER: "Recommend resolving in favor of the Card Member.",
        Outcome.MERCHANT: "Recommend resolving in favor of the Merchant.",
        Outcome.HUMAN_REVIEW: "Recommend human review before a final resolution.",
    }[outcome]
    return Decision(outcome=outcome, confidence=confidence, reason_code=case.reason_code, summary=summary, rationale=rationale, missing_evidence=missing, contradictions=contradictions, requires_human_review=requires_review, decided_at=datetime.now(timezone.utc))

