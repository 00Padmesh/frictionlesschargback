# ResolveLens

> An evidence-first, transparent dispute-resolution prototype for card-member and merchant chargebacks.

ResolveLens helps resolve already-disputed card transactions faster by collecting evidence, extracting the important facts with Mistral AI, applying clear policy rules, and showing every reason behind the recommendation.

It is designed as a hackathon prototype for the **Frictionless Dispute & Chargeback Resolution** challenge. It uses fictional data only and is not a production financial-decisioning system.

## Why ResolveLens?

Disputes often take weeks because important information is scattered across payment records, invoices, carrier tracking, refund ledgers, and messages. Both the card member and merchant may have valid evidence, but neither side can easily see what is missing or why a decision was made.

ResolveLens turns that document-heavy process into an evidence review that is fast, fair, and auditable.

```text
Dispute opened
  -> evidence collected
  -> Mistral extracts structured facts
  -> policy rules evaluate the facts
  -> transparent recommendation or human-review handoff
```

## Core capabilities

- **Evidence-first case workspace** - view a dispute, its parties, amount, reason code, evidence, recommendation, and audit trail in one place.
- **Mistral-powered evidence extraction** - turns pasted evidence into structured facts such as order ID, amount, tracking status, delivery proof, and refund status.
- **Deterministic, transparent decisioning** - Python rules recommend a Card Member outcome, Merchant outcome, or Human Review route.
- **Human-review safeguard** - cases with missing or conflicting evidence are not automatically resolved.
- **Evidence preview and download** - review the original synthetic evidence content from the dashboard.
- **Audit timeline** - records case creation, evidence submission, AI extraction, and decision issuance.
- **Synthetic demo portfolio** - runs end-to-end without real customer data or external merchant integrations.

## How it works

### Example: goods not received

Maya disputes a $120 SoundStore charge because her headphones never arrived.

1. The case is associated with reason code `4554 - Goods or Services Not Received`.
2. The merchant supplies an invoice and carrier tracking record.
3. ResolveLens sends the evidence text to Mistral.
4. Mistral extracts facts such as:

   ```json
   {
     "order_id": "SS-8821",
     "amount": 120,
     "tracking_number": "ZX123",
     "carrier_status": "label_created",
     "delivery_proof": false,
     "refund_found": false
   }
   ```

5. The `4554` policy rule evaluates the facts:

   ```text
   Verified delivery proof? No
   Carrier record only says "label created"? Yes
   Refund record found? No
   ```

6. ResolveLens recommends a **Card Member outcome** and lists its reasons:

   ```text
   A shipping label proves preparation, not carrier acceptance or delivery.
   No verified proof of delivery was supplied.
   ```

If the merchant instead provides a matching, verified proof of delivery, the policy engine recommends a Merchant outcome. If evidence conflicts - for example, delivery is shown in a different city - it routes the case to Human Review.

## Where AI is used

Mistral AI is used for **evidence understanding**, not as the sole financial decision-maker.

| Task | Component | Why |
|---|---|---|
| Read unstructured evidence | `mistral-small-latest` | Extracts facts from messages, invoices, tracking details, and refund statements. |
| Normalize evidence | Mistral structured JSON output | Converts narrative text into fields the policy engine can evaluate. |
| Graceful local fallback | Python regex extractor | Keeps the demo working without a key or network connection. |
| Final recommendation | Deterministic Python rules | Produces consistent, inspectable decisions tied to reason-code requirements. |

This separation is intentional:

```text
Mistral understands evidence.
Policy rules evaluate eligibility.
Humans handle ambiguity.
```

## Supported dispute reason codes

| Code | Reason | Current decision logic |
|---:|---|---|
| `4512` | Multiple Processing | Distinguishes duplicate charges from separate valid orders. |
| `4513` | Credit Not Presented | Checks merchant refund promises against refund-ledger evidence. |
| `4553` | Not as Described / Defective Merchandise | Routes based on return/product-condition and remedy evidence. |
| `4554` | Goods / Services Not Received | Evaluates carrier acceptance, proof of delivery, and refund evidence. |

> The provided chargeback guide informed the demo reason codes. Rules differ by region, card-network program, and policy version; production use requires validated, current policy content and human governance.

## Architecture

```mermaid
flowchart LR
    A[Card Member / Merchant UI] --> B[FastAPI API]
    B --> C[(SQLite)]
    B --> D[Evidence Intake]
    D --> E[Mistral Small Latest]
    D --> F[Local Fallback Extractor]
    E --> G[Structured Evidence Facts]
    F --> G
    G --> H[Policy Decision Engine]
    H --> I[Card Member / Merchant / Human Review]
    I --> J[Explanation and Audit Timeline]
    J --> B
```

## Tech stack

| Area | Technology |
|---|---|
| Frontend | React, Vite, CSS |
| Backend | Python, FastAPI |
| Database | SQLite |
| AI | Mistral API with `mistral-small-latest` |
| Data modelling | Pydantic |
| Testing | Pytest |

## Project structure

```text
amexproject/
├── app/
│   ├── main.py              # FastAPI routes and CORS configuration
│   ├── schemas.py           # API and domain models
│   ├── store.py             # SQLite persistence and seeded demo cases
│   ├── extraction.py        # Mistral + local fallback extraction
│   ├── decision_engine.py   # Explainable policy rules
│   └── rules.py             # Supported reason-code metadata
├── frontend/
│   ├── src/App.jsx          # React dashboard
│   └── src/styles.css       # UI design system
├── tests/
│   └── test_decision_engine.py
├── .env.example
└── requirements.txt
```

## Getting started

### Prerequisites

- Python 3.11+
- Node.js 20+
- pnpm (or npm with equivalent commands)
- A Mistral API key (optional, but recommended)

### 1. Clone and configure

```bash
git clone <your-repository-url>
cd amexproject
```

Create a `.env` file in the project root:

```env
MISTRAL_API_KEY=your_mistral_api_key
MISTRAL_MODEL=mistral-small-latest
```

Do not commit `.env`. It is already ignored by Git.

### 2. Run the backend

#### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The API is available at:

- `http://127.0.0.1:8000/docs` - interactive Swagger documentation
- `http://127.0.0.1:8000/health` - health check

### 3. Run the frontend

Open a second terminal:

```powershell
cd frontend
pnpm install
pnpm run dev
```

Open `http://localhost:5173` in your browser.

## Try the demo

1. Open the ResolveLens dashboard.
2. Select `DSP-1042 - Headphones not received`.
3. Click **Evaluate case** to see the `4554` recommendation.
4. Click **+ Add evidence**.
5. Paste evidence such as:

   ```text
   Order ID: SS-8821. Tracking ZX123 confirms the parcel was delivered on July 12 at 2:14 PM. Signed by M. Patel at the card member delivery address.
   ```

6. Click **Extract with Mistral**.
7. Re-evaluate the case and inspect the updated evidence, recommendation, and audit timeline.
8. Click an evidence item to preview or download its source content.

## API endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | API health status |
| `GET` | `/reason-codes` | Supported dispute reason codes |
| `GET` | `/cases` | Synthetic case queue |
| `GET` | `/cases/{case_id}` | Full case, evidence, decision, and timeline |
| `POST` | `/cases/{case_id}/evidence` | Add evidence without AI extraction |
| `POST` | `/cases/{case_id}/evidence/extract` | Add evidence and extract structured facts with Mistral |
| `POST` | `/cases/{case_id}/evaluate` | Run policy evaluation and save the recommendation |

## Testing

Run policy-engine tests from the project root:

```powershell
python -m pytest -q
```

The included test suite verifies:

- Label-created-only tracking recommends the Card Member outcome.
- Verified delivery recommends the Merchant outcome.
- Contradictory delivery evidence routes to Human Review.
- A promised but missing refund recommends the Card Member outcome.

## Current MVP scope

- Evidence is represented as synthetic text records, not real customer documents.
- Seeded cases already have a reason code assigned.
- The local fallback extractor handles a small number of common patterns when Mistral is unavailable.
- Decisions are recommendations, not real chargeback actions.

## Future improvements

- PDF/image upload and OCR workflow
- Guided card-member intake that suggests and validates a reason code
- Merchant API adapters for order, delivery, and refund systems
- Policy versioning by market and card program
- Role-based access control and encrypted evidence storage
- Fairness and decision-quality dashboards
- Reviewer assignment, comments, and approval workflow

## Privacy and responsible AI

ResolveLens uses synthetic data for demonstrations. A production system would require consent, encryption, retention rules, access controls, monitoring, and review processes appropriate for financial data. AI-assisted outputs should be subject to policy controls and human review where confidence is low or evidence conflicts.

## License

This project is intended for hackathon and educational use. Add your preferred license before public distribution.
