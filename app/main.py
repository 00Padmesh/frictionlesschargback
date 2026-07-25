from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from app.decision_engine import evaluate
from app.extraction import mistral_extract
from app.rules import REASON_CODES
from app.schemas import CaseDetail, DisputeCase, Evidence, EvidenceCreate, ReasonCode
from app.store import add_evidence, add_timeline, get_case, init_db, list_cases, save_decision, seed_demo_data, update_evidence_facts

load_dotenv()

@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    seed_demo_data()
    yield


app = FastAPI(title="ResolveLens API", version="0.1.0", description="Synthetic, evidence-first dispute-resolution backend.", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def case_or_404(case_id: str) -> CaseDetail:
    case = get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Dispute case not found")
    return case


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "resolvelens-api"}


@app.get("/reason-codes", response_model=list[ReasonCode])
def reason_codes() -> list[ReasonCode]:
    return list(REASON_CODES.values())


@app.get("/cases", response_model=list[DisputeCase])
def cases() -> list[DisputeCase]:
    return list_cases()


@app.get("/cases/{case_id}", response_model=CaseDetail)
def case_detail(case_id: str) -> CaseDetail:
    return case_or_404(case_id)


@app.post("/cases/{case_id}/evidence", response_model=Evidence, status_code=201)
def submit_evidence(case_id: str, payload: EvidenceCreate) -> Evidence:
    case_or_404(case_id)
    return add_evidence(case_id, payload.source, payload.evidence_type, payload.filename, payload.content)


@app.post("/cases/{case_id}/evidence/extract", response_model=Evidence)
def extract_evidence(case_id: str, payload: EvidenceCreate) -> Evidence:
    case_or_404(case_id)
    facts = mistral_extract(payload.content)
    evidence = add_evidence(case_id, payload.source, payload.evidence_type, payload.filename, payload.content, facts)
    add_timeline(case_id, "evidence_extracted", f"Structured facts extracted from {payload.filename} using {facts.get('extraction_source', 'Mistral')}.")
    return evidence


@app.post("/cases/{case_id}/evaluate", response_model=CaseDetail)
def evaluate_case(case_id: str) -> CaseDetail:
    case = case_or_404(case_id)
    decision = evaluate(case)
    save_decision(case_id, decision)
    return case_or_404(case_id)
