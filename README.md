# Cloud Support Case Triage & Summarization Agent (ADK)

A multi-agent **Agent Development Kit (ADK)** application that takes a single **support case number** (for example, `CASE-2026-001`) and produces a crisp, executive-ready **5-section triage summary**:

1. **TLDR & Affected GCP Services** — What happened and which Google Cloud services are impacted.
2. **Root Cause & Investigation Status** — Root cause if identified, or a clear breakdown of troubleshooting actions taken so far.
3. **Ownership & TAM Involvement** — Current case owner (name, role, team) and whether a Technical Account Manager (TAM) was involved + their concrete contributions.
4. **Sentiment Assessment & Escalation Decision** — Customer sentiment score/label, SLA breach risk, key signals, and a clear escalation recommendation.
5. **Preventive Recommendations** — Actionable next steps for both the **Customer** and the **GCP / Cloud Support Team** to prevent recurrence.

> **Synthetic Data Notice:** This repository uses a **100% synthetic toy dataset** (`data/synthetic_cases.json`) with fictional companies, contacts, and case numbers (`CASE-2026-001` through `CASE-2026-004`). It contains **no real customer data, internal URLs, or credentials**. The `CaseRepository` protocol (`support_triage_agent/repository.py`) is intentionally pluggable so a real CRM backend can be injected in private enterprise deployments.

---

## Architecture

```mermaid
flowchart TD
    User([User: 'CASE-2026-001']) --> Coord[support_triage_coordinator<br/>LlmAgent + list_available_cases]
    Coord --> Seq[case_triage_pipeline<br/>SequentialAgent]

    subgraph Stage1 [Stage 1: ParallelAgent — case_analysis_parallel]
        Tech[technical_investigator_agent<br/>fetch_support_case, get_case_timeline]
        Owner[ownership_tam_agent<br/>fetch_support_case]
        Sent[sentiment_escalation_agent<br/>assess_customer_sentiment, get_case_timeline]
    end

    Seq --> Stage1
    Tech -->|output_key: technical_analysis| Synth
    Owner -->|output_key: ownership_analysis| Synth
    Sent -->|output_key: sentiment_analysis| Synth

    Synth[Stage 2: recommendations_synthesizer_agent<br/>5-Section Executive Report + save_triage_report] --> State[(Session State & Memory Bank)]
    Synth --> Out([5-Section Triage Summary])

    CB[ADK Callbacks + OpenTelemetry<br/>Input/PII Guardrails & Cloud Trace] -.-> Coord
    CB -.-> Stage1
    CB -.-> Synth
```

### Design Highlights

| Pillar | Implementation |
| :--- | :--- |
| **Tool & Interface Design** | 5 strictly typed ADK tools (`list_available_cases`, `fetch_support_case`, `get_case_timeline`, `assess_customer_sentiment`, `save_triage_report`), Pydantic schemas (`models.py`), and a pluggable `CaseRepository` protocol. |
| **Context & Memory** | `ToolContext` session state (`current_case_number`, `recent_cases`, `last_sentiment`, `saved_reports`), `{current_case_number?}` state templating for follow-up turns, and an environment-driven factory switching between `InMemorySessionService`/`InMemoryMemoryService` (local) and `VertexAiSessionService`/`VertexAiMemoryBankService` (Agent Engine). |
| **Orchestration & Logic** | `LlmAgent` coordinator → `SequentialAgent` → `ParallelAgent` (3 concurrent specialist sub-agents) → Synthesizer `LlmAgent`. Deterministic `before_tool_callback` guardrails validate case IDs and block sensitive patterns (API keys, SSNs, card numbers). |
| **Observability & Tracing** | OpenTelemetry tracing (`opentelemetry-sdk` + optional `CloudTraceSpanExporter`), structured JSON lifecycle logs (`before/after_agent_callback`, `before/after_tool_callback`) capturing per-agent and per-tool latency, plus an ADK evaluation suite (`eval/case_triage.evalset.json`). |
| **Infrastructure & CI/CD** | `pyproject.toml` (`uv` / Python 3.11+), non-root `Dockerfile`, `Makefile`, Terraform IaC (`infra/`) for least-privilege IAM/APIs/Artifact Registry/Staging Bucket, and GitHub Actions CI (`.github/workflows/ci.yml`). |

---

## Sample Synthetic Cases Included

| Case Number | Priority | Status | Scenario | TAM Involved? |
| :--- | :---: | :--- | :--- | :---: |
| `CASE-2026-001` | P1 | In Progress | GKE Autopilot scaling failures due to regional N2D vCPU quota exhaustion | Yes |
| `CASE-2026-002` | P2 | Open - Investigating | BigQuery slot contention & nightly ETL timeouts (root cause under investigation) | Yes |
| `CASE-2026-003` | P3 | Resolved | VPC Service Controls perimeter blocking Cloud Run access to Secret Manager | No |
| `CASE-2026-004` | P1 | Open - Escalated | Cloud SQL PostgreSQL replication lag spikes after bulk schema migration | Yes |

---

## Quickstart (Local)

### Prerequisites
- Python 3.11+ and [`uv`](https://docs.astral.sh/uv/) (or `pip`)
- Either a **Gemini API key** (`GOOGLE_API_KEY`) or a **Google Cloud project** with Vertex AI enabled

### 1. Install dependencies
```bash
cp .env.example .env
# Edit .env and add your GOOGLE_API_KEY (or set GOOGLE_GENAI_USE_VERTEXAI=TRUE + project ID)
uv sync --extra dev
```

### 2. Run in ADK Web UI or CLI
```bash
# Interactive ADK Web UI (http://localhost:8000)
make web

# Or single-case CLI run
make run
```
In the chat box, simply type a case number such as:
```text
CASE-2026-001
```
Then try follow-up questions like *"Which cases have we reviewed so far?"* or *"Compare that with CASE-2026-003"*.

### 3. Run Unit Tests, Linting & ADK Evaluation
```bash
make lint
make test
make eval   # Runs eval/case_triage.evalset.json against the configured model
```

---

## Deploying to Google Cloud (Sandbox / Vertex AI)

### 1. Provision GCP APIs, Least-Privilege Service Account & Staging Bucket (Terraform)
```bash
cd infra
terraform init
terraform apply -var="project_id=YOUR_GCP_PROJECT_ID" -var="region=us-central1"
cd ..
```

### 2. Deploy to Vertex AI Agent Engine
```bash
export GOOGLE_CLOUD_PROJECT="YOUR_GCP_PROJECT_ID"
export GOOGLE_CLOUD_LOCATION="us-central1"
make deploy-agent-engine
```

### 3. Or Deploy as an ADK API Server on Cloud Run
```bash
export GOOGLE_CLOUD_PROJECT="YOUR_GCP_PROJECT_ID"
export GOOGLE_CLOUD_LOCATION="us-central1"
make deploy-cloud-run
```

---

## Project Structure

```text
.
├── .github/workflows/ci.yml      # GitHub Actions: ruff lint, pytest, Docker build
├── Dockerfile                    # Non-root Python 3.11 container for Cloud Run
├── Makefile                      # Common dev, test, eval, and deploy commands
├── pyproject.toml                # Dependencies, ruff, and pytest configuration
├── data/
│   └── synthetic_cases.json      # 100% synthetic toy support cases
├── eval/
│   ├── case_triage.evalset.json  # ADK trajectory & response evaluation set
│   └── test_config.json          # ADK evaluation pass thresholds
├── infra/
│   ├── main.tf                   # GCP APIs, least-privilege SA, GCS staging, Artifact Registry
│   ├── variables.tf
│   └── outputs.tf
├── support_triage_agent/
│   ├── __init__.py               # Exports root_agent for ADK discovery
│   ├── agent.py                  # Coordinator + SequentialAgent + ParallelAgent + Synthesizer
│   ├── config.py                 # Pydantic settings
│   ├── models.py                 # Pydantic domain & report schemas
│   ├── observability.py          # OpenTelemetry, Cloud Trace, and ADK guardrail callbacks
│   ├── repository.py             # Pluggable CaseRepository + SyntheticJsonCaseRepository
│   ├── runtime.py                # SessionService / MemoryService factories & CLI runner
│   └── tools.py                  # Typed ADK tools
└── tests/
    ├── test_agent_structure.py   # Verifies multi-agent ADK topology
    ├── test_observability.py     # Verifies guardrails & lifecycle callbacks
    └── test_tools.py             # Verifies tools, sentiment scoring, and session state
```
