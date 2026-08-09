# CONTEXT

PROJECT: AI Interview Agent for The AI Cohort hackathon.

## API (must match exactly)
- POST /interview/start { candidateId }
- POST /interview/answer { sessionId, questionId, answer }
- GET /interview/{sessionId}/report
- GET /health

## Rules
- Minimums: 8 questions, 4 distinct days, server-enforced.
- question.topic = curriculum days[].title.
- isFollowUp must be causally linked to previous answer.

## Demo candidate: cand_0042 Priya Nair
- Strong: days 3, 13, 22
- Weak: 27 (12% vs 30% cost), 30
- Skipped: 9 (hybrid search), 19 (agent memory)
- Plan days: [3, 27, 9, 19, 13]

## Stack
- FastAPI, Python 3.11+, in-memory sessions, OpenAI optional, MOCK_LLM for demo.
- Person B frontend: React localhost:5173
