# TEST.md — AI Interview Agent

Working request/response reference for the backend API.
Update this file after any change to endpoint shape or behavior.

All responses below were captured live from a real run (mock mode) — not hand-typed.

## Server mode (confirmed)

- Running server was launched with `MOCK_LLM=1` inherited from shell env — **mock/demo mode**,
  no LLM calls, deterministic output.
- `.env` has a real key configured (`OPENAI_API_KEY` set, `OPENAI_BASE_URL` =
  `https://generativelanguage.googleapis.com/v1beta/openai/`, `OPENAI_MODEL=gemini-3.6-flash`)
  but `MOCK_LLM` is **unset** in `.env` itself.
- ⚠️ A fresh `uvicorn` launch *without* `MOCK_LLM=1` explicitly set in the shell will hit the
  real Gemini API and can hit the free-tier ~5 req/min quota (429s) mid-interview.
- **For demos/judging:** always launch with `MOCK_LLM=1` explicitly set — don't rely on `.env`.

```powershell
$env:MOCK_LLM = "1"
uvicorn app.main:app --reload --port 8000
```

## Note on tooling

`jq` is not installed on this machine, so `curl ... | jq` commands below will fail locally.
Use the PowerShell (`Invoke-RestMethod`) versions instead — confirmed working. `curl | jq`
versions are kept for judges/machines that do have `jq` installed.

---

## 1. Health check

**PowerShell**
```powershell
Invoke-RestMethod -Method Get -Uri http://localhost:8000/health
```

**curl (if jq available)**
```bash
curl -s http://localhost:8000/health | jq
```

**Verified**
```json
{ "status": "ok" }
```

---

## 2. Start interview — `POST /interview/start`

**PowerShell**
```powershell
$r = Invoke-RestMethod -Method Post -Uri http://localhost:8000/interview/start `
  -ContentType 'application/json' `
  -Body '{"candidateId":"cand_0042"}'
$r | ConvertTo-Json -Depth 10
```

**curl (if jq available)**
```bash
curl -s -X POST http://localhost:8000/interview/start \
  -H "Content-Type: application/json" \
  -d "{\"candidateId\":\"cand_0042\"}" | jq
```

**Verified response (MOCK_LLM=1, cand_0042)** — sessionId is random per call
(`sess_` + 6 hex chars); text/topic/day/difficulty are deterministic.
```json
{
  "sessionId": "sess_296f58",
  "candidateId": "cand_0042",
  "status": "in_progress",
  "question": {
    "questionId": "q_001",
    "text": "On Day 3 you ran 20 test inputs and ended with zero parse failures. What was the failure mode you had to fix to get from your first pass to a clean run, and how did the JSON schema make your chain-of-thought output more reliable?",
    "topic": "Chain-of-Thought & Structured Reasoning",
    "day": 3,
    "isFollowUp": false,
    "difficulty": "recall"
  },
  "progress": {
    "questionsAsked": 1,
    "distinctDaysCovered": 1,
    "minQuestionsRequired": 8,
    "minDaysRequired": 4
  }
}
```

---

## 3. Submit answer — `POST /interview/answer`

Replace `sess_XXXXXX` with the real `sessionId` from step 2.

**PowerShell**
```powershell
$body = @{
  sessionId  = "sess_XXXXXX"
  questionId = "q_001"
  answer     = "Trailing commentary after the JSON block broke parsing. I added stop sequences and instructed output-only JSON."
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri http://localhost:8000/interview/answer `
  -ContentType 'application/json' -Body $body
```

**curl (if jq available)**
```bash
curl -s -X POST http://localhost:8000/interview/answer \
  -H "Content-Type: application/json" \
  -d "{\"sessionId\":\"sess_XXXXXX\",\"questionId\":\"q_001\",\"answer\":\"Trailing commentary after the JSON block broke parsing. I added stop sequences and instructed output-only JSON.\"}" | jq
```

**Verified response for answer 1 (q_001 → q_002)**
```json
{
  "sessionId": "sess_296f58",
  "status": "in_progress",
  "question": {
    "questionId": "q_002",
    "text": "You kept all 20 inputs parsing cleanly at the end. When you hardened structured output with stop sequences, what was the tradeoff between a strict cutoff and a loose one, and how did you pick where to cut off without truncating useful reasoning?",
    "topic": "Chain-of-Thought & Structured Reasoning",
    "day": 3,
    "isFollowUp": true,
    "difficulty": "applied"
  },
  "progress": {
    "questionsAsked": 2,
    "distinctDaysCovered": 1,
    "minQuestionsRequired": 8,
    "minDaysRequired": 4
  },
  "report": null
}
```

### Canned MOCK_LLM sequence (verified, 8 answers → complete)

| # | questionId answered | Next questionId | day | topic | isFollowUp | difficulty | questionsAsked | distinctDaysCovered |
|---|---------------------|-----------------|-----|-------|-----------|------------|----------------|---------------------|
| 1 | q_001 | q_002 | 3 | Chain-of-Thought & Structured Reasoning | true | applied | 2 | 1 |
| 2 | q_002 | q_003 | 13 | RAG Evaluation & Faithfulness | false | applied | 3 | 1 |
| 3 | q_003 | q_004 | 13 | RAG Evaluation & Faithfulness | true | systems-thinking | 4 | 2 |
| 4 | q_004 | q_005 | 27 | Cost Optimization | false | recall | 5 | 2 |
| 5 | q_005 | q_006 | 27 | Cost Optimization | true | applied | 6 | 3 |
| 6 | q_006 | q_007 | 19 | Agent Memory & State Management | false | recall | 7 | 3 |
| 7 | q_007 | q_008 | 9 | Metadata Filtering & Hybrid Search | false | recall | 8 | 4 |
| 8 | q_008 | — | — | — | — | — | 8 (final) | 5 |

The 8th answer returns `"status": "complete"` with `"question": null` and a populated
`"report"` (full body in section 5).

---

## 4. Report (mid-session) — `GET /interview/{sessionId}/report`

**PowerShell**
```powershell
Invoke-RestMethod -Method Get -Uri http://localhost:8000/interview/sess_XXXXXX/report
```

**curl (if jq available)**
```bash
curl -s http://localhost:8000/interview/sess_XXXXXX/report | jq
```

**Verified while `in_progress`**
```json
{
  "sessionId": "sess_296f58",
  "candidateId": "cand_0042",
  "status": "in_progress",
  "report": null
}
```

---

## 5. Report (complete) — after 8 questions / 4 distinct days

Same endpoint as step 4, called after `status` flips to `"complete"`.

**Verified final report**
```json
{
  "sessionId": "sess_296f58",
  "candidateId": "cand_0042",
  "status": "complete",
  "report": {
    "overallSummary": "Priya demonstrated solid reasoning on structured output and RAG faithfulness, and gave a thoughtful but incomplete plan on cost optimization. She approached the skipped agent-memory and hybrid-search topics conceptually, showing good instincts that need hands-on reinforcement.",
    "strengths": [
      { "topic": "Chain-of-Thought & Structured Reasoning", "day": 3, "evidence": "Zero parse failures across all 20 test inputs; clearly tied JSON schema to reliable output." },
      { "topic": "RAG Evaluation & Faithfulness", "day": 13, "evidence": "Correctly identified faithfulness as the worst metric and articulated the faithfulness/recall tradeoff." },
      { "topic": "Cost Optimization", "day": 27, "evidence": "Named the right cost drivers and proposed concrete instrumentation to close the 12% vs 30% gap." }
    ],
    "growthAreas": [
      { "topic": "Agent Memory & State Management", "day": 19, "evidence": "Skipped in the run; reasoned about checkpointing conceptually.", "suggestedNextStep": "Build a checkpoint-based resume flow in LangGraph with a recovery test." },
      { "topic": "Metadata Filtering & Hybrid Search", "day": 9, "evidence": "Skipped in the run; rationale for hybrid search stayed high level.", "suggestedNextStep": "Complete a hybrid search mission with BM25 + vector fusion and measure the latency cost." }
    ],
    "coverageMap": [
      { "day": 3, "topicsCovered": ["Chain-of-Thought & Structured Reasoning"], "depthReached": "applied" },
      { "day": 13, "topicsCovered": ["RAG Evaluation & Faithfulness"], "depthReached": "systems-thinking" },
      { "day": 27, "topicsCovered": ["Cost Optimization"], "depthReached": "applied" },
      { "day": 19, "topicsCovered": ["Agent Memory & State Management"], "depthReached": "recall" },
      { "day": 9, "topicsCovered": ["Metadata Filtering & Hybrid Search"], "depthReached": "recall" }
    ],
    "communicationNotes": "Clear, direct answers; good instincts on tradeoffs, thinner on concrete measurements for the weaker areas.",
    "readinessSignal": "close"
  }
}
```

> Note: mock demo `readinessSignal` is **`close`** (the canned `mock_responses.REPORT`),
> matching the rubric for Priya — strong on prompting/RAG, weak on deployment/skipped topics.
> The real-LLM path may produce `not yet | close | ready | strong` per the report rubric.

---

## 6. Error cases (verified)

| Case | Status | Body |
|------|--------|------|
| `POST /interview/start` with no `candidateId` | 400 | `{"detail": "Missing candidateId"}` |
| `POST /interview/start` with unknown candidate (`cand_9999`) | 404 | `{"detail": "Candidate with ID 'cand_9999' not found."}` |
| `POST /interview/answer` with no `sessionId` | 404 | `{"detail": "Session missing"}` |
| `POST /interview/answer` with unknown `sessionId` | 404 | `{"detail": "Session not found"}` |
| `POST /interview/answer` on a complete session | 404 | `{"detail": "Session is complete"}` |
| `POST /interview/answer` with wrong `questionId` | 400 | `{"detail": "questionId mismatch"}` |
| `POST /interview/answer` with empty/whitespace `answer` | 422 | `{"detail": "Answer cannot be empty or exceed 4000 characters."}` |
| `POST /interview/answer` with `answer` > 4000 chars | 422 | Pydantic `string_too_long` (max_length 4000) |
| `GET /interview/{sessionId}/report` with unknown session | 404 | `{"detail": "Interview session 'sess_zzz' not found."}` |

---

## Known issues / gotchas

- `jq` not installed on dev machine — use `Invoke-RestMethod` locally, `curl | jq` on judge machines.
- Server env var `MOCK_LLM` must be set **in the shell**, not just `.env`, or a restart may
  silently fall through to the real Gemini API and hit rate limits mid-demo.
- Always confirm mode before a demo:
  ```powershell
  python -c "import os; from dotenv import load_dotenv; load_dotenv(); print('MOCK_LLM:', os.getenv('MOCK_LLM'))"
  ```

## Next steps to finish this file

- [x] Run the full 8-turn flow once, save each response, replace the placeholder blocks above.
- [x] Confirm `readinessSignal` for Priya matches expected rubric — mock returns `close`.
- [x] Verify `GET /health`, error cases (400/404/422) still return expected shapes.
- [ ] Re-run once with `MOCK_LLM=0` + real key to confirm real-LLM path also matches schema
      (budget for Gemini free-tier rate limit — space calls out).
