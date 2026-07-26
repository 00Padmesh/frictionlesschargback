from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pypdf import PdfReader
from dotenv import load_dotenv

from app.decision_engine import evaluate
from app.extraction import mistral_extract, suggest_reason_code
from app.rules import REASON_CODES
from app.schemas import CaseCreate, CaseDetail, CaseStatus, DisputeCase, Evidence, EvidenceCreate, ReasonCode, ReasonCodeSuggestion, ReasonCodeSuggestionRequest
from app.store import add_evidence, add_timeline, create_case, get_case, get_evidence_file_path, init_db, list_cases, list_resolved_cases, now, reopen_case, reset_demo_data, save_decision, seed_demo_data, update_evidence_facts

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
UPLOAD_DIR = Path("uploads")
ALLOWED_UPLOAD_TYPES = {".txt", ".pdf", ".png", ".jpg", ".jpeg"}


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


@app.post("/reason-codes/suggest", response_model=ReasonCodeSuggestion)
def recommend_reason_code(payload: ReasonCodeSuggestionRequest) -> ReasonCodeSuggestion:
    return ReasonCodeSuggestion(**suggest_reason_code(payload.description))


@app.post("/cases", response_model=DisputeCase, status_code=201)
def create_dispute_case(payload: CaseCreate) -> DisputeCase:
    if payload.reason_code not in REASON_CODES:
        raise HTTPException(status_code=400, detail="Unsupported reason code")
    case = DisputeCase(id=f"DSP-{uuid4().hex[:6].upper()}", reason_code=payload.reason_code, title=payload.title, card_member_name=payload.card_member_name, merchant_name=payload.merchant_name, amount=payload.amount, transaction_date=payload.transaction_date, status=CaseStatus.EVIDENCE_PENDING, description=payload.description, created_at=now())
    create_case(case)
    add_timeline(case.id, "case_opened", "Card member created a new synthetic dispute case.")
    return case


@app.get("/cases/resolved", response_model=list[CaseDetail])
def resolved_cases() -> list[CaseDetail]:
    return list_resolved_cases()


@app.get("/cases/{case_id}", response_model=CaseDetail)
def case_detail(case_id: str) -> CaseDetail:
    return case_or_404(case_id)


@app.post("/demo/reset", response_model=list[DisputeCase])
def reset_demo() -> list[DisputeCase]:
    reset_demo_data()
    return list_cases()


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


@app.post("/cases/{case_id}/evidence/upload", response_model=Evidence, status_code=201)
async def upload_evidence(
    case_id: str,
    file: UploadFile = File(...),
    source: str = Form(...),
    evidence_type: str = Form(...),
    note: str = Form(""),
) -> Evidence:
    case_or_404(case_id)
    suffix = Path(file.filename or "evidence.txt").suffix.lower()
    if suffix not in ALLOWED_UPLOAD_TYPES:
        raise HTTPException(status_code=400, detail="Upload a TXT, PDF, PNG, JPG, or JPEG file")
    raw = await file.read()
    if len(raw) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Maximum file size is 10 MB")
    safe_name = f"{uuid4().hex[:8]}-{Path(file.filename or 'evidence').name}"
    destination = UPLOAD_DIR / case_id / safe_name
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(raw)
    if suffix == ".pdf":
        try:
            extracted = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(raw)).pages)
        except Exception:
            extracted = ""
    elif suffix == ".txt":
        extracted = raw.decode("utf-8", errors="replace")
    else:
        extracted = ""
    content = "\n".join(part for part in [note.strip(), extracted.strip()] if part)
    if content:
        facts = mistral_extract(content)
    else:
        facts = {"extraction_source": "file_upload", "note": "Image stored successfully. OCR extraction is not enabled in this MVP."}
    evidence = add_evidence(case_id, source, evidence_type, file.filename or "uploaded-evidence", content or "[Binary image evidence uploaded]", facts, str(destination))
    add_timeline(case_id, "file_uploaded", f"{source} uploaded {evidence_type}: {evidence.filename}.")
    return evidence


@app.get("/evidence/{evidence_id}/download")
def download_evidence_file(evidence_id: str):
    path = get_evidence_file_path(evidence_id)
    if not path or not Path(path).is_file():
        raise HTTPException(status_code=404, detail="Original uploaded file not found")
    return FileResponse(path, filename=Path(path).name.split("-", 1)[-1])


@app.post("/cases/{case_id}/evaluate", response_model=CaseDetail)
def evaluate_case(case_id: str) -> CaseDetail:
    case = case_or_404(case_id)
    decision = evaluate(case)
    save_decision(case_id, decision)
    return case_or_404(case_id)


@app.post("/cases/{case_id}/reopen", response_model=CaseDetail)
def reopen_resolved_case(case_id: str) -> CaseDetail:
    case_or_404(case_id)
    if not reopen_case(case_id):
        raise HTTPException(status_code=400, detail="Only a resolved case can be reopened")
    return case_or_404(case_id)
