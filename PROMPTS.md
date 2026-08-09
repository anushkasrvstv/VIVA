# PROMPTS.md

# VIVA — AI Interview Agent
## AI-Assisted Development Log

This document records the actual prompts used during the development of **VIVA — AI Interview Agent**, in the order they were run. It exists so judges/organizers can verify the build was genuinely produced through an AI-assisted ("vibe coding") workflow rather than pre-written and retrofitted with a fake log.

**Team size:** 3 people
**AI tools used:** Claude, Antigravity, Cursor, ChatGPT, UX Pilot, VS Code AI / GitHub Copilot

Between the major prompts below, we also used AI interactively for debugging, refactoring, explaining errors, and small fixes. Those were short back-and-forth exchanges ("fix this error", "why is this endpoint failing", "refactor this component") and are summarized, not individually transcribed, in the Iterative Debugging section.

---

## 0. Shared Kickoff — Project Scaffold

**Tool:** Antigravity (Claude)
**Run by:** Whole team, together

```
We're building an AI Interview Agent for a hackathon. It conducts a multi-turn
technical interview with a candidate based on their progress through a 31-day
AI engineering curriculum, then produces structured feedback at the end.

I'm pasting three documents: (1) the curriculum JSON, (2) a sample candidate
profile, (3) the technical specification defining the required API contract.

[PASTED CURRICULUM JSON / CANDIDATE PROFILE / TECH SPEC]

Scaffold a monorepo with:
- /backend  — API server implementing the exact contract in the tech spec
- /frontend — chat-style web UI
- /shared   — TypeScript/Pydantic types generated from the schemas above, used
  by both sides so we never drift out of sync

Set up package.json / pyproject.toml, a README with run instructions, and a
.env.example for the LLM API key. Don't implement business logic yet — just
the skeleton, matching the endpoint paths, methods, and request/response
shapes exactly as specified in the tech spec I pasted.
```

**Purpose:** Generated the initial repo structure, shared types, and dev workflow. Team split into backend/agent logic, frontend/UX, and integration+add-ons after this point.

---

## 1. Backend & Agent Logic

### Prompt 1 — Data Layer

**Tool:** Claude / Cursor

```
Using the curriculum JSON and candidate profile schema I pasted earlier,
build a data access layer in /backend/data:

1. A CurriculumStore that loads the 31-day JSON and exposes:
   - getDay(dayNumber)
   - getTopicsByModule(moduleName)
   - searchByKeyword(keyword) — simple in-memory search over topics/objectives,
     no vector DB needed unless the curriculum is huge
   - getToolsUsed(dayNumber)

2. A CandidateProfileStore that loads a candidate profile and exposes:
   - getCompletedDays()
   - getSkippedTopics()
   - getWeakSignals() — anything flagged low-confidence, retried multiple
     times, or explicitly skipped
   - getStrongSignals() — high-scoring or fast-completed missions

3. An InterviewPlanner that combines both stores to produce a ranked list of
   candidate "interview topics": at least 4 distinct curriculum days, weighted
   toward topics with weak signals (test understanding) but including at
   least 2 strong-signal topics (let them show off, builds rapport).

Write this as pure functions/classes with no LLM calls yet — just
deterministic data logic. Include unit tests using the sample candidate
profile I pasted.
```

**Purpose:** Built the interview planning and curriculum access layer with deterministic, testable logic.

---

### Prompt 2 — Interview Session Orchestrator (State Machine)

**Tool:** Claude

```
Build /backend/orchestrator/InterviewSession.ts (or .py) implementing a
state machine for a single interview session:

States: NOT_STARTED -> WARMUP -> CORE_QUESTIONING -> FOLLOWUP -> WRAPUP -> COMPLETE

Each session holds:
- sessionId, candidateId
- the ranked topic list from InterviewPlanner
- full turn history (question, answer, topic, day, timestamp)
- a running "coverage" counter: which curriculum days have been touched,
  how many total questions asked
- current difficulty level (starts at "explain the concept", can escalate to
  "why this over the alternative" or "what would break this in production")

Expose:
- startSession(candidateId) -> first question + session state
- submitAnswer(sessionId, answer) -> next question (or wrap-up) + updated state
- getSession(sessionId) -> full state for debugging

Enforce the minimum requirements as hard constraints in code, not just
prompting: at least 8 questions, at least 4 distinct curriculum days covered,
before the state machine is allowed to transition to WRAPUP. If those aren't
met yet, force the next topic selection to close the gap.

Persist sessions in-memory (a Map/dict) since we don't need persistence
beyond the hackathon demo — but structure it behind an interface so we could
swap in Redis later.
```

**Purpose:** Implemented the interview state machine, coverage tracking, and hard-constraint enforcement (8+ questions, 4+ curriculum days) in code rather than relying on prompting alone.

---

### Prompt 3 — AI Interviewer Persona & Question Generation

**Tool:** Claude

```
Now write the LLM prompting layer in /backend/agent/interviewer.ts.

This is the core "personality" of the product, so be deliberate:

System prompt for the interviewer persona:
- A senior AI engineer conducting a real technical interview, not a quiz bot.
- Conversational, warm but rigorous — like a good staff engineer interviewer.
- Never reveals it's grading; never says "correct!" or "wrong!" mid-interview.
- Reacts naturally to what the candidate actually said before moving on
  ("Interesting that you went with X there — walk me through why not Y").
- Adapts difficulty: if an answer is vague or surface-level, the NEXT question
  on that topic should probe deeper (ask for a concrete example, a tradeoff,
  or "what would you do differently now"). If the answer is strong, move on
  to a new topic rather than dwelling.
- Grounds every question in the candidate's actual curriculum data — cite
  the specific day/module/tool from their profile, don't ask generic
  "what is RAG" questions in a vacuum.

Function: generateNextQuestion(session, plannedTopic)
- Input: full session state (including all prior Q&A) + the topic selected
  by the orchestrator
- Output: { question: string, isFollowUp: boolean, targetDay: number,
  difficulty: "recall" | "applied" | "systems-thinking" }
- Must use the full conversation history as context so follow-ups genuinely
  reference the candidate's own prior wording, not generic templates.

Function: shouldFollowUp(session, lastAnswer)
- Returns true if the last answer was thin/evasive/generic and warrants a
  probing follow-up on the SAME topic before moving to a new one, vs false
  if we should advance to the next planned topic.

Use structured output (JSON mode / tool calling) for both functions so the
orchestrator can parse them reliably — no free-text parsing.
```

**Purpose:** Defined the interviewer personality, adaptive follow-up logic, and structured JSON output contract for reliable backend parsing.

---

### Prompt 4 — Feedback Generation

**Tool:** Claude

```
Build /backend/agent/feedback.ts: generateFeedback(session) -> structured report.

Given the full transcript (all Q&A across topics/days), produce:

{
  overallSummary: string,          // 2-3 sentences, direct and specific
  strengths: [{ topic, day, evidence }],   // cite what they actually said
  growthAreas: [{ topic, day, evidence, suggestedNextStep }],
  coverageMap: [{ day, topicsCovered, depthReached }],  // maps back to the
                                                          // 4+ days requirement
  communicationNotes: string,       // clarity, structure of explanations —
                                     // this is an interview-skills program too
  readinessSignal: "not yet" | "close" | "ready" | "strong"
}

Ground every claim in a specific quote or paraphrase from the transcript —
no generic "good job!" filler. This is the deliverable the candidate actually
keeps, so it needs to read like real interviewer feedback, not a rubric dump.
```

**Purpose:** Implemented personalized, transcript-grounded post-interview feedback.

---

### Prompt 5 — Backend API Wiring

**Tool:** Cursor + Claude

```
Now implement the actual HTTP endpoint(s) exactly as defined in the tech
spec I pasted at the start — match the path, method, request/response JSON
shape precisely, including field names and status codes.

Wire it to InterviewSession + interviewer.ts + feedback.ts. Add:
- Input validation matching the spec's required fields
- Sensible error responses (session not found, malformed answer, etc.)
- A health check endpoint
- CORS enabled for the frontend origin

Write a Postman-style curl script in /backend/test-requests.sh that exercises
a full 8+ question interview end to end against a sample candidate profile,
so we can demo from the terminal even if the frontend isn't ready.
```

**Purpose:** Implemented and validated backend APIs against the required spec, matching request/response schema exactly.

---

## 2. Frontend & Interview Experience

### Prompt 6 — Chat UI Scaffold

**Tool:** Cursor

```
Build a chat-style interview UI in /frontend using React + Tailwind.

Screens:
1. Landing: pick a candidate profile (dropdown/cards from the sample profiles),
   "Start Interview" button.
2. Interview screen: chat bubble transcript (interviewer left, candidate right),
   text input + send, typing indicator while waiting for the next question,
   a subtle progress indicator showing "Day X of curriculum • Question N of ~10"
   (don't reveal exact total, real interviews don't do that).
3. Report screen: renders the structured feedback JSON as a readable report —
   strengths/growth areas as cards, a coverage map as a simple visual (e.g.
   a row of the 31 days with the interviewed ones highlighted), readiness
   signal as a clear badge at the top.

For now, call a mock API module in /frontend/api/mockInterview.ts that
returns fake but realistic responses matching the tech spec's shape, so I
can build this fully before the real backend is ready. Make the mock easy
to swap for the real endpoint later (single fetch wrapper, one file to edit).
```

**Purpose:** Built the primary interview UI against a mocked API so frontend and backend work could proceed in parallel.

---

### Prompt 7 — Interview Flow Polish

**Tool:** Cursor

```
Now make the interview screen feel like a real conversation, not a form:
- Stream the interviewer's question in token-by-token (or fake-stream if the
  API isn't actually streaming yet) so it doesn't just pop in instantly.
- Disable input while waiting for the next question; show a "thinking" state
  that varies phrasing ("reviewing your answer...", "following up...") instead
  of a static spinner.
- Auto-scroll to the latest message.
- Let the candidate see which curriculum day/topic the current question is
  about, shown subtly (small tag above the question bubble), so it doesn't
  feel like trivia out of nowhere.
- Add a graceful "Wrap up early" option that still forces the backend's
  minimum-coverage rules — if they try to end early before 8 questions/4 days,
  show why the interview isn't done yet rather than silently blocking.
```

**Purpose:** Improved conversational realism — streaming, typing states, auto-scroll, contextual topic tags.

---

### Prompt 8 — UI Redesign Pass

**Tool:** UX Pilot → converted via Cursor + ChatGPT
**Note:** Run *after* the functional chat UI (Prompts 6–7) already worked — this was a visual redesign pass on top of a working prototype, not the starting point.

```
Design a modern SaaS-style interface for an AI Interview Agent.

Include:

- Landing page
- Chat interface
- Progress tracker
- AI typing indicator
- Interview summary dashboard
- Responsive layout
- Clean visual hierarchy
- Accessibility-focused design

Generate a professional interface suitable for implementation using React and
Tailwind CSS.
```

**Purpose:** Used for visual design ideation once the functional flow was already proven, to raise the polish level before the demo.

---

### Prompt 9 — Convert Redesign into Code

**Tool:** Cursor + ChatGPT

```
Convert the provided UI design into a React + Tailwind implementation.

Requirements:

- Match the design closely
- Build reusable components
- Maintain responsiveness
- Follow modern React best practices
- Preserve spacing, typography, and layout consistency
```

**Purpose:** Merged the UX Pilot redesign into the existing working codebase without breaking the already-integrated interview flow.

---

### Prompt 10 — Report Dashboard Depth

**Tool:** Cursor

```
Enrich the report screen:
- Strengths/growth-area cards should show the actual quote from the
  transcript that the feedback is based on (small collapsible "show my
  answer" under each point) so the candidate trusts the feedback isn't
  generic.
- Coverage map: 31-day strip, color-coded by depth reached
  (not touched / recall-level / applied / systems-thinking).
- A "replay transcript" toggle that shows the full Q&A conversation again
  underneath the report.
- Export button: download the report as a clean PDF or markdown file.
- Make the readiness badge ("ready" / "close" / "not yet") visually the
  first thing a candidate sees — that's the emotional payoff of the whole
  flow.
```

**Purpose:** Built the final feedback/report experience, transcript-grounded and exportable.

---

## 3. Integration

### Prompt 11 — Connect Frontend to Real Backend

**Tool:** Cursor

```
Swap the mock API module for real fetch calls to the backend. Match
request/response shapes exactly to the tech spec. Add basic error handling
(backend down, malformed response) with a friendly fallback UI, and a
loading skeleton for the initial candidate-profile fetch.

Do a full end-to-end run: start interview -> answer 8+ questions across
4+ days -> see the final report render correctly.
```

**Purpose:** Completed end-to-end integration between real backend and polished frontend.

---

## 4. Add-On Features (Implemented)

Three add-ons were selected and built to differentiate the submission beyond the core requirements.

### Add-on 1 — Debug Reasoning Panel

**Tool:** Claude

```
Add a small "interviewer reasoning" debug panel (toggleable, off by default)
that shows why the last question was chosen: which topic, why (weak signal /
strong signal / follow-up), and current difficulty level. This is huge for
judging demos — it makes the adaptivity visible instead of a black box.
```

**Purpose:** Makes the orchestrator's adaptive question-selection logic visible for demo purposes instead of being a black box.

---

### Add-on 2 — Curriculum-Grounded RAG for Question Accuracy

**Tool:** Claude

```
Instead of letting the LLM freely invent questions, retrieve the specific
learning objectives and tools for the target day from CurriculumStore and
inject them directly into the question-generation prompt as required
grounding context, with an instruction to reference at least one specific
tool or objective by name. Add a simple check: reject/regenerate a question
if it doesn't mention anything from the retrieved context.
```

**Purpose:** Ensures generated questions are grounded in the actual curriculum data rather than hallucinated generic questions, with a regeneration check as a guardrail.

---

### Add-on 3 — Live Coverage Progress Bar

**Tool:** Cursor

```
Render a real-time progress element: "4/4 days • 9/8 questions" that fills
in as the interview proceeds, sourced directly from the orchestrator's
coverage counter — not decorative, it's the actual enforcement logic made
visible. Judges like seeing the requirement satisfied transparently.
```

**Purpose:** Surfaces the orchestrator's hard-constraint enforcement (8+ questions, 4+ days) directly in the UI, tying the visible progress bar to real backend state rather than a cosmetic counter.

---

## 5. Demo Preparation

### Prompt 12 — Demo Script & Fallback

**Tool:** Claude

```
We have working backend and frontend. Write a 90-second demo script for
judges: which candidate profile to pick (one with clear strong + weak
signals so the adaptivity is visible), what answers to give to trigger a
follow-up question on purpose, and what to point out on the final report
screen. Also write a fallback: if the live LLM call is slow/flaky during
judging, a cached full transcript + report we can show instead.
```

**Purpose:** Prepared a reliable, reproducible judging demo plus an offline fallback in case of live-call latency or failure.

---

## 6. Iterative Debugging (Summarized)

Throughout development, AI tools were used interactively for short debugging and refinement exchanges rather than standalone documented prompts. Representative examples:

- Fix this React error.
- Explain this TypeScript error.
- Help debug this Express route.
- Why is this API returning a 500 response?
- Refactor this component.
- Optimize this backend function.
- Fix merge conflicts.
- Explain this stack trace.
- Why is state not updating correctly?
- Help resolve deployment issues.

---

## 7. Human Contributions

The team was directly responsible for:

- Project idea and problem analysis
- System architecture decisions
- Feature and add-on selection
- Prompt engineering and refinement
- Backend implementation
- Frontend implementation
- API integration
- UI customization and redesign integration
- Business logic
- Testing
- Debugging
- Deployment
- Documentation
- Final project review

All AI-generated outputs were manually reviewed, modified, tested, and integrated before becoming part of the final application.

---

## 8. AI Usage Declaration

AI was used as a development assistant across planning, architecture, UI ideation, scaffolding, debugging, documentation, and implementation support, using Claude, Antigravity, Cursor, ChatGPT, UX Pilot, and GitHub Copilot at different stages, as documented above.

Final design decisions, application logic, integrations, testing, and deployment were completed by the 3-person development team. All AI-generated content was reviewed and refined before inclusion in the final project.
