# Viva — AI Cohort Interview (Frontend)

Chat-style interview UI for the AI Cohort Interview Agent hackathon.

## Screens

1. **Landing** — pick a candidate profile, start interview
2. **Interview** — chat transcript, typing indicator, subtle progress
3. **Report** — structured feedback, coverage map, readiness badge

## Run

```bash
cd frontend
npm install
npm run dev
```

## API swap

Interview calls go through `src/api/client.ts`.

- **Mock (default):** no env needed — uses `src/api/mockInterview.ts`
- **Real backend:** create `.env` with:

```env
VITE_API_URL=http://localhost:8000
```

That is the only file/config change needed to point at `POST /api/interview`.

## Tech spec contract

```json
// Start
{ "sessionId": "...", "candidate": { ... } }
→ { "reply": "...", "done": false }

// Turn
{ "sessionId": "...", "message": "..." }
→ { "reply": "...", "done": false }

// End
→ { "reply": "...", "done": true, "feedback": { "summary", "strengths", "gaps", "next" } }
```

Optional UI fields on responses: `meta` (curriculum day / question number) and `feedback.readiness` / `feedback.coverageDays`.
