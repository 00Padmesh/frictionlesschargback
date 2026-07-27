from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class CaseStatus(str, Enum):
    OPEN = "open"
    EVIDENCE_PENDING = "evidence_pending"
    READY_TO_EVALUATE = "ready_to_evaluate"
    HUMAN_REVIEW = "human_review"
    RESOLVED = "resolved"


class Outcome(str, Enum):
    CARD_MEMBER = "card_member"
    MERCHANT = "merchant"
    HUMAN_REVIEW = "human_review"


class ReasonCode(BaseModel):
    code: str
    title: str
    description: str


class ReasonCodeSuggestionRequest(BaseModel):
    description: str = Field(min_length=8, max_length=2000)


class ReasonCodeSuggestion(BaseModel):
    reason_code: str
    title: str
    confidence: int = Field(ge=0, le=100)
    rationale: str
    source: str


class CaseCreate(BaseModel):
    title: str = Field(min_length=4, max_length=120)
    card_member_name: str = Field(default="Padmesh Shukla", min_length=2, max_length=80)
    merchant_name: str = Field(min_length=2, max_length=120)
    amount: float = Field(gt=0, le=1000000)
    transaction_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    description: str = Field(min_length=8, max_length=2000)
    reason_code: str


class EvidenceCreate(BaseModel):
    source: str = Field(description="card_member, merchant, transaction_system, carrier, or refund_ledger")
    evidence_type: str = Field(description="invoice, carrier_tracking, refund_record, statement, photo, or message")
    filename: str = "pasted-evidence.txt"
    content: str = Field(min_length=1, max_length=20000)


class Evidence(BaseModel):
    id: str
    case_id: str
    source: str
    evidence_type: str
    filename: str
    content: str
    facts: dict[str, Any] = Field(default_factory=dict)
    file_uploaded: bool = False
    created_at: datetime


class Decision(BaseModel):
    outcome: Outcome
    confidence: int = Field(ge=0, le=100)
    reason_code: str
    summary: str
    rationale: list[str]
    missing_evidence: list[str] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    requires_human_review: bool = False
    decided_at: datetime


class TimelineEvent(BaseModel):
    event_type: str
    message: str
    created_at: datetime


class DisputeCase(BaseModel):
    id: str
    reason_code: str
    title: str
    card_member_name: str
    merchant_name: str
    amount: float
    currency: str = "INR"
    transaction_date: str
    status: CaseStatus
    description: str
    created_at: datetime


class CaseDetail(DisputeCase):
    evidence: list[Evidence] = Field(default_factory=list)
    decision: Decision | None = None
    timeline: list[TimelineEvent] = Field(default_factory=list)
