# AI Interview Agent (FastAPI)

Hackathon submission: a FastAPI backend that runs a live AI interview against a
31-day applied-AI curriculum for a candidate, evaluates each answer, and
produces a readiness report with a `readinessSignal`.

Built for **The AI Cohort** (31 days of applied AI engineering). Ships with a
canned demo mode (`MOCK_LLM=1`) so judges can run the whole interview without an
API key.

## Architecture

```mermaid
flowchart LR
  subgraph Client
    A[Person B frontend<br/>localhost / hosted]
    S[scripts/simulate_interview.py]
  end

  A -->|REST JSON (camelCase)| API[FastAPI app.main:app<br/>:8000]
  S -->|REST JSON| API

  API --> R1[POST /interview/start]
  API --> R2[POST /interview/answer]
  API --> R3[GET /interview/{sessionId}/report]
  API --> R4[GET /debug/day/{day} - dev only]

  R1 --> ORCH[app/agent/orchestrator.py]
  R2 --> ORCH
  R3 --> SR[app/session_store.py]

  ORCH --> PL[app/agent/planner.py<br/>plan + follow-up logic]
  ORCH --> PR[app/agent/prompts.py<br/>prompt builders]
  ORCH --> LLM[app/agent/llm.py<br/>call_openai_json]
  ORCH --> REP[app/agent/report.py<br/>deterministic + LLM report]
  ORCH --> RAG[app/rag/curriculum_index.py<br/>chunk + embed/keyword RAG]
  ORCH --> MOCK[app/agent/mock_responses.py<br/>MOCK_LLM=1 canned flow]

  LLM --> P[OpenAI-compatible provider<br/>Gemini endpoint or OpenAI]
  PR --> RAG
```

Flow: `start` builds the interview plan (planner), generates Q1, and stores the
session. Each `answer` evaluates the response, logs the question day/topic,
decides follow-up vs next day, and generates the next question. When the
completion gate is met (>= 8 questions, >= 4 distinct days) it builds the
report and returns it with `status: complete`.

## Setup

### Prerequisites

Python 3.10+ (tested on 3.14). Windows, macOS, and Linux all supported.

### Install

```bash
python -m venv venv
venv\Scripts\activate      # Windows (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
```

### Environment variables

Copy/set these in a `.env` file (or in the shell) before running:

| Variable          | Purpose | Default |
|-------------------|---------|---------|
| `OPENAI_API_KEY`  | Provider API key (a Gemini key works via the OpenAI-compatible endpoint). | *(none)* |
| `OPENAI_BASE_URL` | OpenAI-compatible base URL. Gemini: `https://generativelanguage.googleapis.com/v1beta/openai/` | *(none = real OpenAI)* |
| `OPENAI_MODEL`    | Model used for questions/evaluations/report. | `gpt-4o-mini` |
| `MOCK_LLM`        | `1` = canned demo interview (no API key needed). | unset |
| `CORS_ORIGINS`    | Comma-separated origins allowed for the frontend (e.g. Person B's app). | `*` (allow all) |

### Run the server

```bash
uvicorn app.main:app --port 8000
```

API docs (Swagger UI): http://localhost:8000/docs

## Demo mode — no API key required

For judges or quick demos, set `MOCK_LLM=1` to replay a canned 8-question
interview for candidate `cand_0042` (Priya Nair) instead of calling the LLM
provider. No API key needed.

```bash
set MOCK_LLM=1        # PowerShell; macOS/Linux: export MOCK_LLM=1
uvicorn app.main:app --port 8000
```

The canned sequence in `app/agent/mock_responses.py` covers 5 distinct days
(3, 13, 27, 19, 9) across 8 questions and completes with a report.

### Full demo with curl

1. Start an interview:

```bash
curl -s -X POST http://localhost:8000/interview/start \
  -H "Content-Type: application/json" -d "{\"candidateId\":\"cand_0042\"}"
```

Take `sessionId` and `questionId` from the response.

2. Answer 8 questions in a loop, always using the latest `questionId` returned:

```powershell
$r = Invoke-RestMethod -Method Post -Uri http://localhost:8000/interview/start `
  -ContentType 'application/json' -Body '{"candidateId":"cand_0042"}'
$sid = $r.sessionId
$qid = $r.question.questionId
for ($i = 1; $i -le 8; $i++) {
  $r = Invoke-RestMethod -Method Post -Uri http://localhost:8000/interview/answer `
    -ContentType 'application/json' `
    -Body (@{sessionId = $sid; questionId = $qid; answer = "Demo answer $i"} | ConvertTo-Json)
  Write-Host "answered $qid"
  if ($r.report) { break }
  $qid = $r.question.questionId
}
```

3. Fetch the final report:

```bash
curl -s http://localhost:8000/interview/sess_XXXXXX/report
```

The response contains `"status":"complete"` and a non-null `"report"` whose
`readinessSignal` is `"close"` (Priya: strong on prompting/RAG, weak on
deployment/skipped topics — matching the rubric).

### Same demo with curl + jq (if jq is installed)

```bash
SID=$(curl -s -X POST http://localhost:8000/interview/start \
  -H "Content-Type: application/json" -d '{"candidateId":"cand_0042"}' | jq -r .sessionId)
QID=q_001
for i in $(seq 1 8); do
  RESP=$(curl -s -X POST http://localhost:8000/interview/answer \
    -H "Content-Type: application/json" \
    -d "{\"sessionId\":\"$SID\",\"questionId\":\"$QID\",\"answer\":\"Demo answer $i\"}")
  echo "$RESP" | jq '{status, next: (.question | {questionId, day, isFollowUp, topic})}'
  QID=$(echo "$RESP" | jq -r '.question.questionId // empty')
  [ -z "$QID" ] && break
done
curl -s http://localhost:8000/interview/$SID/report | jq '{status, readinessSignal: .report.readinessSignal}'
```

### Automated demo (one command)

```bash
python scripts/simulate_interview.py            # http://localhost:8000
python scripts/simulate_interview.py http://localhost:9876 cand_0042
```

The script runs the full 8-answer canned interview against a running local
server and prints each question's day/topic, then the report `readinessSignal`.

## Real LLM mode

Unset `MOCK_LLM` and configure `OPENAI_API_KEY` (+ `OPENAI_BASE_URL` /
`OPENAI_MODEL`) in `.env`. Free-tier Gemini quotas are low (~5 req/min), so the
interview runs slowly and may hit 429s with retry delays — use demo mode for
presentations.

## Connect the Person B frontend

The React UI in `../frontend` (Viva) talks to this backend through a small
**chat adapter** router (`app/routes/chat.py`) that wraps the exact REST API
above — the required endpoints are unchanged. It exposes:

| Method | Path | Purpose |
|--------|------|---------|
| GET  | `/api/candidates` | Candidate profiles in the frontend `Candidate` shape (`member`/`missions`/`signals`). |
| POST | `/api/interview` | Chat protocol: `{sessionId, candidate}` starts, `{sessionId, message}` answers, `{sessionId, action:"wrap_up"}` wraps up. Returns `{reply, done, feedback?, meta?}`. |

To connect the frontend, create `frontend/.env` (already committed):

```env
VITE_API_URL=http://localhost:8000
```

The backend maps any frontend candidate id that isn't a backend id to the demo
candidate `cand_0042`, so the interview/report stay grounded in real curriculum
and daily-progress data. Adapter tests live in `tests/test_chat_adapter.py`.

## Logging

The orchestrator logs question `day` and `topic` for every turn
(`start` / `answer` / `next` / `complete`), including the answer quality and
session progress. **Answer text is never logged.** See
`app/logging_config.py` and `app/agent/orchestrator.py`.

## API

| Method | Path | Purpose |
|--------|------|---------|
| GET  | `/health` | Liveness check. |
| POST | `/interview/start` | Start an interview for a candidate. |
| POST | `/interview/answer` | Submit an answer (max 4000 chars, questionId must match). |
| GET  | `/interview/{sessionId}/report` | Report once the session is complete. |
| GET  | `/debug/day/{day}` | **Dev only** — RAG chunk for a curriculum day. |

All response bodies use camelCase keys (`sessionId`, `questionId`, `isFollowUp`,
`distinctDaysCovered`, `readinessSignal`, ...).

## Curriculum RAG

`app/rag/curriculum_index.py` chunks each curriculum day into one document and
retrieves context for question/report generation. It embeds with OpenAI
`text-embedding-3-small`, falling back to a keyword index when no key is set, in
`MOCK_LLM` mode, or on embedding failure. The dev-only `/debug/day/{day}` route
shows the stored chunk and active backend (`mode: vector|keyword`).

## Tests

```bash
python -m pytest tests -q     # 60 tests, no API key needed (MOCK_LLM fixtures)
```
