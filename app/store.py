import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.schemas import CaseDetail, CaseStatus, Decision, DisputeCase, Evidence, TimelineEvent


DATA_DIR = Path("data")
DB_PATH = DATA_DIR / "resolvelens.db"


def now() -> datetime:
    return datetime.now(timezone.utc)


def _connection() -> sqlite3.Connection:
    DATA_DIR.mkdir(exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with _connection() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS cases (
              id TEXT PRIMARY KEY, reason_code TEXT NOT NULL, title TEXT NOT NULL,
              card_member_name TEXT NOT NULL, merchant_name TEXT NOT NULL, amount REAL NOT NULL,
              currency TEXT NOT NULL, transaction_date TEXT NOT NULL, status TEXT NOT NULL,
              description TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS evidence (
              id TEXT PRIMARY KEY, case_id TEXT NOT NULL, source TEXT NOT NULL,
              evidence_type TEXT NOT NULL, filename TEXT NOT NULL, content TEXT NOT NULL,
              facts TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS decisions (
              case_id TEXT PRIMARY KEY, payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS timeline (
              id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT NOT NULL, event_type TEXT NOT NULL,
              message TEXT NOT NULL, created_at TEXT NOT NULL
            );
            """
        )
        columns = {row["name"] for row in db.execute("PRAGMA table_info(evidence)").fetchall()}
        if "file_path" not in columns:
            db.execute("ALTER TABLE evidence ADD COLUMN file_path TEXT")


def _as_case(row: sqlite3.Row) -> DisputeCase:
    payload = dict(row)
    payload["created_at"] = datetime.fromisoformat(payload["created_at"])
    return DisputeCase(**payload)


def list_cases() -> list[DisputeCase]:
    with _connection() as db:
        rows = db.execute("SELECT * FROM cases ORDER BY created_at DESC").fetchall()
    return [_as_case(row) for row in rows]


def list_resolved_cases() -> list[CaseDetail]:
    """Return completed cases ordered newest decision first."""
    with _connection() as db:
        rows = db.execute("SELECT id FROM cases WHERE status = ?", (CaseStatus.RESOLVED.value,)).fetchall()
    resolved = [case for row in rows if (case := get_case(row["id"])) and case.decision]
    return sorted(resolved, key=lambda case: case.decision.decided_at, reverse=True)


def get_case(case_id: str) -> CaseDetail | None:
    with _connection() as db:
        row = db.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
        if not row:
            return None
        evidence_rows = db.execute("SELECT * FROM evidence WHERE case_id = ? ORDER BY created_at", (case_id,)).fetchall()
        timeline_rows = db.execute("SELECT event_type, message, created_at FROM timeline WHERE case_id = ? ORDER BY id", (case_id,)).fetchall()
        decision_row = db.execute("SELECT payload FROM decisions WHERE case_id = ?", (case_id,)).fetchone()
    evidence = []
    for item in evidence_rows:
        payload = dict(item)
        payload["facts"] = json.loads(payload["facts"])
        payload["file_uploaded"] = bool(payload.pop("file_path", None))
        payload["created_at"] = datetime.fromisoformat(payload["created_at"])
        evidence.append(Evidence(**payload))
    timeline = []
    for item in timeline_rows:
        payload = dict(item)
        payload["created_at"] = datetime.fromisoformat(payload["created_at"])
        timeline.append(TimelineEvent(**payload))
    decision = Decision(**json.loads(decision_row["payload"])) if decision_row else None
    return CaseDetail(**_as_case(row).model_dump(), evidence=evidence, timeline=timeline, decision=decision)


def create_case(case: DisputeCase) -> None:
    with _connection() as db:
        db.execute(
            "INSERT INTO cases VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (case.id, case.reason_code, case.title, case.card_member_name, case.merchant_name, case.amount, case.currency, case.transaction_date, case.status.value, case.description, case.created_at.isoformat()),
        )


def add_evidence(case_id: str, source: str, evidence_type: str, filename: str, content: str, facts: dict | None = None, file_path: str | None = None) -> Evidence:
    evidence = Evidence(id=f"EV-{uuid4().hex[:8].upper()}", case_id=case_id, source=source, evidence_type=evidence_type, filename=filename, content=content, facts=facts or {}, file_uploaded=bool(file_path), created_at=now())
    with _connection() as db:
        db.execute("INSERT INTO evidence (id, case_id, source, evidence_type, filename, content, facts, created_at, file_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (evidence.id, evidence.case_id, evidence.source, evidence.evidence_type, evidence.filename, evidence.content, json.dumps(evidence.facts), evidence.created_at.isoformat(), file_path))
    add_timeline(case_id, "evidence_added", f"{source} submitted {evidence_type}: {filename}.")
    return evidence


def get_evidence_file_path(evidence_id: str) -> str | None:
    with _connection() as db:
        row = db.execute("SELECT file_path FROM evidence WHERE id = ?", (evidence_id,)).fetchone()
    return row["file_path"] if row and row["file_path"] else None


def update_evidence_facts(evidence_id: str, facts: dict) -> None:
    with _connection() as db:
        db.execute("UPDATE evidence SET facts = ? WHERE id = ?", (json.dumps(facts), evidence_id))


def add_timeline(case_id: str, event_type: str, message: str) -> None:
    with _connection() as db:
        db.execute("INSERT INTO timeline (case_id, event_type, message, created_at) VALUES (?, ?, ?, ?)", (case_id, event_type, message, now().isoformat()))


def save_decision(case_id: str, decision: Decision) -> None:
    with _connection() as db:
        db.execute("INSERT OR REPLACE INTO decisions (case_id, payload) VALUES (?, ?)", (case_id, decision.model_dump_json()))
        status = CaseStatus.HUMAN_REVIEW.value if decision.requires_human_review else CaseStatus.RESOLVED.value
        db.execute("UPDATE cases SET status = ? WHERE id = ?", (status, case_id))
    add_timeline(case_id, "decision_issued", f"Recommendation issued: {decision.outcome.value}.")


def reopen_case(case_id: str) -> bool:
    """Return a resolved case to evidence collection while retaining its audit history."""
    with _connection() as db:
        row = db.execute("SELECT payload FROM decisions WHERE case_id = ?", (case_id,)).fetchone()
        if not row:
            return False
        previous = Decision(**json.loads(row["payload"]))
        db.execute("DELETE FROM decisions WHERE case_id = ?", (case_id,))
        db.execute("UPDATE cases SET status = ? WHERE id = ?", (CaseStatus.EVIDENCE_PENDING.value, case_id))
    add_timeline(case_id, "case_reopened", f"Case reopened after a previous {previous.outcome.value} recommendation. New evidence can now be submitted.")
    return True


def seed_demo_data() -> None:
    if list_cases():
        return
    created = now()
    demo_cases = [
        DisputeCase(id="DSP-1042", reason_code="4554", title="Headphones not received", card_member_name="Maya Patel", merchant_name="SoundStore", amount=120.00, transaction_date="2026-07-10", status=CaseStatus.READY_TO_EVALUATE, description="Card member reports that wireless headphones never arrived.", created_at=created),
        DisputeCase(id="DSP-1043", reason_code="4513", title="Promised refund missing", card_member_name="Jordan Lee", merchant_name="Trail Outfitters", amount=89.50, transaction_date="2026-07-02", status=CaseStatus.READY_TO_EVALUATE, description="Merchant acknowledged a refund but no credit appears on the account.", created_at=created),
        DisputeCase(id="DSP-1044", reason_code="4554", title="Delivery evidence conflicts", card_member_name="Avery Chen", merchant_name="HomeByte", amount=249.00, transaction_date="2026-07-06", status=CaseStatus.READY_TO_EVALUATE, description="Delivery is claimed, but the evidence lists a different city.", created_at=created),
    ]
    for case in demo_cases:
        create_case(case)
        add_timeline(case.id, "case_opened", "Synthetic demo dispute created.")
    add_evidence("DSP-1042", "merchant", "invoice", "invoice-SS-8821.txt", "Order ID: SS-8821. Amount: $120.00. Wireless headphones.", {"order_id": "SS-8821", "amount": 120, "invoice_found": True})
    add_evidence("DSP-1042", "carrier", "carrier_tracking", "tracking-ZX123.txt", "Tracking ZX123: Label created July 11. No carrier acceptance scan. No delivery event.", {"tracking_number": "ZX123", "carrier_status": "label_created", "delivery_proof": False})
    add_evidence("DSP-1042", "refund_ledger", "refund_record", "refund-ledger.txt", "No refund found for order SS-8821.", {"refund_found": False})
    add_evidence("DSP-1043", "merchant", "message", "merchant-email.txt", "We have approved your refund of $89.50. It will appear shortly.", {"refund_promised": True, "amount": 89.5})
    add_evidence("DSP-1043", "refund_ledger", "refund_record", "refund-ledger.txt", "No refund record found for the original transaction.", {"refund_found": False})
    add_evidence("DSP-1044", "carrier", "carrier_tracking", "delivery-proof.txt", "Order HB-77 delivered in Dallas, TX. Recipient signature: J. Smith.", {"delivery_proof": True, "delivery_city": "Dallas", "recipient": "J. Smith", "address_match": False})


def reset_demo_data() -> None:
    """Restore the synthetic portfolio to its initial, unevaluated state."""
    with _connection() as db:
        db.execute("DELETE FROM decisions")
        db.execute("DELETE FROM evidence")
        db.execute("DELETE FROM timeline")
        db.execute("DELETE FROM cases")
    seed_demo_data()
