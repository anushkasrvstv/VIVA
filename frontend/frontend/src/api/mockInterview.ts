import type {
  Candidate,
  CoverageDepth,
  CoverageProgress,
  DayDepth,
  Feedback,
  FeedbackPoint,
  InterviewRequest,
  InterviewResponse,
  ReadinessLevel,
} from '../types/interview'
import curriculumData from '../data/curriculum.json'

const MIN_QUESTIONS = 8
const MIN_DAYS = 4

interface ScriptTurn {
  day: number
  dayTitle: string
  question: string
}

interface MissionPick {
  day: number
  title: string
  angle: 'strength' | 'gap'
}

interface AnswerRecord {
  day: number
  text: string
  depth: CoverageDepth
}

interface SessionState {
  candidate: Candidate
  turn: number
  followUpsUsed: number
  touchedDays: number[]
  questionsAsked: number
  script: ScriptTurn[]
  answers: AnswerRecord[]
  dayDepth: Map<number, CoverageDepth>
  topicSignals: Map<number, { knowledge: 'Weak' | 'Partial' | 'Strong'; confidence: 'Low' | 'Medium' | 'High' }>
}

const sessions = new Map<string, SessionState>()

const DEPTH_RANK: Record<CoverageDepth, number> = {
  untouched: 0,
  recall: 1,
  applied: 2,
  systems: 3,
}

function delay(ms: number) {
  return new Promise((r) => setTimeout(r, ms))
}

function maxDepth(a: CoverageDepth, b: CoverageDepth): CoverageDepth {
  return DEPTH_RANK[a] >= DEPTH_RANK[b] ? a : b
}

function inferDepth(text: string): CoverageDepth {
  const t = text.toLowerCase()
  const systems =
    /trade-?off|latency|throughput|production|observab|rollback|scale|architect|failure mode|cost|sla|throughput|k8s|kubernetes/
  const applied =
    /built|implement|deploy|code|api|vector|embed|prompt|agent|docker|rag|retriev|mcp|langchain|chunk/
  if (text.length > 160 && systems.test(t)) return 'systems'
  if (text.length > 90 && (applied.test(t) || systems.test(t))) return 'applied'
  if (text.length > 40 && applied.test(t)) return 'applied'
  return 'recall'
}

function clipQuote(text: string, max = 200): string {
  const t = text.trim().replace(/\s+/g, ' ')
  if (t.length <= max) return t
  return `${t.slice(0, max - 1)}…`
}

function getCurriculumDayInfo(day: number) {
  const days = (curriculumData as any).days as Array<any>
  return days.find((d) => d.day === day) ?? null
}

function analyzeAnswerForFollowUp(text: string, day: number) {
  const t = text.toLowerCase()
  const info = getCurriculumDayInfo(day)
  const tools: string[] = info?.tools?.map((s: string) => s.toLowerCase()) ?? []

  const foundTools = tools.filter((tool) => t.includes(tool))

  // generic tech keywords to pick up concepts even if not in day tools
  const keywords = [
    'vector',
    'embedding',
    'cosine',
    'euclid',
    'recall',
    'throughput',
    'latency',
    'k8s',
    'kubernetes',
    'docker',
    'mcp',
    'langchain',
    'pinecone',
    'chromadb',
    'openai',
  ]
  const foundKeywords = keywords.filter((k) => t.includes(k))

  const concepts = [...new Set([...foundTools, ...foundKeywords])]

  const depth = inferDepth(text)
  const signal = depth === 'systems' ? 'Strong' : depth === 'applied' ? 'Partial' : 'Weak'

  return { concepts, signal }
}

function buildInterviewerInsight(opts: {topic: string; reason: string; signal: 'Weak'|'Partial'|'Strong'; questionType: string}) {
  const difficulty = opts.signal === 'Strong' ? 'Hard' : opts.signal === 'Partial' ? 'Medium' : 'Easy'
  return {
    topic: opts.topic,
    reason: opts.reason,
    signal: opts.signal,
    difficulty: difficulty as 'Easy' | 'Medium' | 'Hard',
    questionType: (opts.questionType as any) ?? 'Clarify',
  }
}

function recordAnswer(session: SessionState, text: string, day: number) {
  if (!text.trim()) return
  const depth = inferDepth(text)
  session.answers.push({ day, text: text.trim(), depth })
  const prev = session.dayDepth.get(day) ?? 'untouched'
  session.dayDepth.set(day, maxDepth(prev, depth))
}

function detectHedging(text: string): boolean {
  const t = text.toLowerCase()
  return /\b(i think|i guess|probably|maybe|i'm not sure|not sure|could be|might be|i'd|i would|i feel)\b/.test(t)
}

function mapDepthToKnowledge(d: CoverageDepth): 'Weak' | 'Partial' | 'Strong' {
  if (d === 'systems') return 'Strong'
  if (d === 'applied') return 'Partial'
  return 'Weak'
}

function updateTopicSignal(session: SessionState, day: number, depth: CoverageDepth, text: string) {
  const hedged = detectHedging(text)
  const knowledge = mapDepthToKnowledge(depth)
  let confidence: 'Low' | 'Medium' | 'High' = hedged ? 'Low' : depth === 'systems' ? 'High' : depth === 'applied' ? 'Medium' : 'Medium'
  const prev = session.topicSignals.get(day)
  if (!prev) {
    session.topicSignals.set(day, { knowledge, confidence })
    return
  }
  // prefer stronger knowledge and higher confidence
  const orderK = { Weak: 0, Partial: 1, Strong: 2 }
  const orderC = { Low: 0, Medium: 1, High: 2 }
  const chosenKnowledge = orderK[knowledge] > orderK[prev.knowledge] ? knowledge : prev.knowledge
  const chosenConfidence = orderC[confidence] > orderC[prev.confidence] ? confidence : prev.confidence
  session.topicSignals.set(day, { knowledge: chosenKnowledge, confidence: chosenConfidence })
}

function coverageFrom(session: SessionState): CoverageProgress {
  const daysCovered = new Set(session.touchedDays).size
  const blockers: string[] = []
  if (session.questionsAsked < MIN_QUESTIONS) {
    blockers.push(
      `${session.questionsAsked} of ${MIN_QUESTIONS} minimum questions asked`,
    )
  }
  if (daysCovered < MIN_DAYS) {
    blockers.push(`${daysCovered} of ${MIN_DAYS} curriculum days covered`)
  }
  return {
    questionsAsked: session.questionsAsked,
    minQuestions: MIN_QUESTIONS,
    daysCovered,
    minDays: MIN_DAYS,
    canWrapUp: blockers.length === 0,
    blockers: blockers.length ? blockers : undefined,
  }
}

function noteQuestion(session: SessionState, day: number) {
  session.questionsAsked += 1
  if (!session.touchedDays.includes(day)) {
    session.touchedDays.push(day)
  }
  if (!session.dayDepth.has(day)) {
    session.dayDepth.set(day, 'recall')
  }
}

function buildScript(candidate: Candidate): ScriptTurn[] {
  const passed = candidate.missions.filter((m) => m.passed && !m.skipped)
  const struggled = candidate.missions.filter(
    (m) => (m.attempts && m.attempts >= 4) || m.passed === false,
  )
  const skipped = candidate.missions.filter((m) => m.skipped)

  const picks: MissionPick[] = []

  const addFrom = (list: typeof passed) => {
    for (const m of list) {
      if (!picks.some((p) => p.day === m.day)) {
        picks.push({ day: m.day, title: m.title, angle: 'strength' })
      }
      if (picks.length >= 5) break
    }
  }

  addFrom(struggled.length ? struggled : passed)
  addFrom(passed.filter((m) => m.day >= 21))
  addFrom(passed.filter((m) => m.day >= 7 && m.day <= 15))
  addFrom(passed)

  if (skipped.length && !picks.some((p) => p.day === skipped[0].day)) {
    picks.splice(2, 0, {
      day: skipped[0].day,
      title: skipped[0].title,
      angle: 'gap',
    })
  }

  const unique = [...new Map(picks.map((p) => [p.day, p])).values()].slice(0, 5)

  const turns: ScriptTurn[] = []
  for (const pick of unique) {
    turns.push({
      day: pick.day,
      dayTitle: pick.title,
      question: questionFor(pick, candidate),
    })
    turns.push({
      day: pick.day,
      dayTitle: pick.title,
      question: followUpFor(pick),
    })
  }

  let i = 0
  while (turns.length < 8 && unique.length) {
    const base = unique[i % unique.length]
    turns.push({
      day: base.day,
      dayTitle: base.title,
      question: deeperProbe(base, turns.length),
    })
    i += 1
  }

  return turns.slice(0, 9)
}

function questionFor(pick: MissionPick, candidate: Candidate): string {
  const name = candidate.member.name.split(' ')[0]
  if (pick.angle === 'gap') {
    return `${name}, I noticed Day ${pick.day} (${pick.title}) was skipped in your cohort path. How would you approach that topic if you had to ship something related next week?`
  }
  const templates = [
    `Let's start with Day ${pick.day} — ${pick.title}. Walk me through what you built and the key engineering decision you made.`,
    `On Day ${pick.day} (${pick.title}), how did you validate that your solution would hold up beyond the happy path?`,
    `Day ${pick.day} covered ${pick.title}. If you had to explain your design to a skeptical senior engineer, what would you emphasize?`,
    `Looking at ${pick.title} (Day ${pick.day}): what trade-off did you consciously accept, and what would you change now?`,
  ]
  return templates[pick.day % templates.length]
}

function followUpFor(pick: MissionPick): string {
  const followUps = [
    `Interesting. Dig one level deeper — what failure mode worried you most for ${pick.title}?`,
    `How would that change if latency or cost constraints tightened by 10×?`,
    `What would you measure in production to know this piece is healthy?`,
    `Can you contrast that approach with an alternative you considered and rejected?`,
  ]
  return followUps[pick.day % followUps.length]
}

function deeperProbe(pick: MissionPick, n: number): string {
  const probes = [
    `Still on Day ${pick.day}: how did retrieval or embeddings show up in your mental model for ${pick.title}?`,
    `For ${pick.title}, where does the human stay in the loop versus full automation?`,
    `Suppose a teammate rewrote ${pick.title} overnight — what review comments would you leave?`,
    `Connect ${pick.title} to something earlier in the cohort. What dependency surprised you?`,
  ]
  return probes[n % probes.length]
}

function adaptiveNudge(day: number, dayTitle: string): string {
  return `I'd like more concrete detail on Day ${day} (${dayTitle}). What did you actually implement, and what broke the first time you tried?`
}

function readinessFor(candidate: Candidate): ReadinessLevel {
  const { missionsFirstTry, missionsCompleted, commitDays } = candidate.signals
  const skipCount = candidate.missions.filter((m) => m.skipped).length
  const score =
    missionsFirstTry * 2 + missionsCompleted + commitDays - skipCount * 4
  if (score >= 90) return 'strong'
  if (score >= 70) return 'ready'
  if (score >= 50) return 'developing'
  return 'needs-work'
}

function bestAnswerForDay(
  answers: AnswerRecord[],
  day?: number,
): AnswerRecord | undefined {
  const pool = day
    ? answers.filter((a) => a.day === day)
    : [...answers]
  if (!pool.length) return answers[0]
  return pool.sort((a, b) => DEPTH_RANK[b.depth] - DEPTH_RANK[a.depth] || b.text.length - a.text.length)[0]
}

function buildDayDepth(session: SessionState): DayDepth[] {
  return Array.from({ length: 31 }, (_, i) => {
    const day = i + 1
    return {
      day,
      depth: session.dayDepth.get(day) ?? 'untouched',
    }
  })
}

function buildFeedback(session: SessionState): Feedback {
  const candidate = session.candidate
  const coverageDays = [...new Set(session.touchedDays)].sort((a, b) => a - b)
  const readiness = readinessFor(candidate)
  const first = candidate.member.name.split(' ')[0]
  const answers = session.answers

  const strongMissions = candidate.missions
    .filter((m) => m.passed && (m.attempts ?? 99) <= 2)
    .slice(0, 3)
  const weakMissions = candidate.missions
    .filter((m) => m.skipped || m.passed === false || (m.attempts ?? 0) >= 4)
    .slice(0, 3)

  const strengthDetails: FeedbackPoint[] = strongMissions.map((m, i) => {
    const ans =
      bestAnswerForDay(answers, m.day) ??
      answers[i] ??
      answers[answers.length - 1]
    return {
      point: `Solid grasp of Day ${m.day} (${m.title}) — explanations tied back to concrete build choices.`,
      day: m.day,
      quote: ans ? clipQuote(ans.text) : undefined,
    }
  })

  if (strengthDetails.length < 2) {
    const ans = answers.find((a) => a.depth === 'systems' || a.depth === 'applied') ?? answers[0]
    strengthDetails.push({
      point:
        'Communicates cohort experience in plain language without hiding behind buzzwords.',
      day: ans?.day,
      quote: ans ? clipQuote(ans.text) : undefined,
    })
    const ans2 = answers[1] ?? answers[0]
    strengthDetails.push({
      point:
        'Maintains composure under follow-ups and revises answers when pressed.',
      day: ans2?.day,
      quote: ans2 ? clipQuote(ans2.text) : undefined,
    })
  }

  const gapDetails: FeedbackPoint[] = weakMissions.map((m, i) => {
    const ans =
      bestAnswerForDay(answers, m.day) ??
      answers[answers.length - 1 - (i % Math.max(1, answers.length))]
    return {
      point: m.skipped
        ? `Day ${m.day} (${m.title}) was skipped — interview answers stayed high-level here.`
        : `Day ${m.day} (${m.title}) needs sharper depth — trade-offs and failure modes were thin.`,
      day: m.day,
      quote: ans ? clipQuote(ans.text) : undefined,
    }
  })

  if (gapDetails.length < 2) {
    const thin = [...answers].sort((a, b) => a.text.length - b.text.length)[0]
    gapDetails.push({
      point:
        'Production concerns (observability, cost, rollback) appeared late or vaguely.',
      day: thin?.day,
      quote: thin ? clipQuote(thin.text) : undefined,
    })
  }

  // Prefer quoting thinner answers on gaps when possible
  for (const g of gapDetails) {
    if (!g.quote && answers.length) {
      const thin = [...answers].sort((a, b) => a.text.length - b.text.length)[0]
      g.quote = clipQuote(thin.text)
      g.day = thin.day
    }
  }

  const nextMap: Record<ReadinessLevel, string[]> = {
    strong: [
      'Rehearse a 2-minute system walkthrough of your capstone with explicit trade-offs.',
      'Prepare one war-story about an MCP or multi-agent failure and how you recovered.',
      'Write a short design note comparing your vector DB choice vs. an alternative.',
    ],
    ready: [
      'Drill follow-ups on RAG evaluation metrics until you can cite numbers from your labs.',
      'Sketch deployment topology (Docker/K8s) on a whiteboard and narrate it out loud.',
      'Revisit any skipped day and produce a one-page “how I’d catch up” plan.',
    ],
    developing: [
      'Re-do the mission with the most attempts; journal what changed on the successful try.',
      'Practice explaining embeddings → retrieval → generation as a single pipeline.',
      'Schedule a mock interview focused only on agentic AI and MCP.',
    ],
    'needs-work': [
      'Prioritize completing skipped missions before another full interview loop.',
      'Build a tiny end-to-end RAG demo you can demo in under five minutes.',
      'Pair with a peer to pressure-test Day 7–12 fundamentals twice this week.',
    ],
  }

  const summaryBy: Record<ReadinessLevel, string> = {
    strong: `${first} demonstrates interview-ready command of the AI Cohort stack, with clear engineering judgment across ${coverageDays.length} curriculum days.`,
    ready: `${first} is close to interview-ready: core concepts land, and a few targeted drills will sharpen production storytelling.`,
    developing: `${first} shows genuine cohort progress, but answers need more concrete systems detail before a high-stakes technical screen.`,
    'needs-work': `${first} has gaps that would surface quickly in a real interview — focus on fundamentals and skipped missions first.`,
  }

  const strengthSlice = strengthDetails.slice(0, 4)
  const gapSlice = gapDetails.slice(0, 4)

  // Build topicSignals from session.topicSignals map
  const topicSignals: {
    topic: string
    day?: number
    knowledge: 'Weak' | 'Partial' | 'Strong'
    confidence: 'Low' | 'Medium' | 'High'
  }[] = []
  for (const [day, sig] of session.topicSignals.entries()) {
    const info = getCurriculumDayInfo(day)
    topicSignals.push({ topic: info?.title ?? `Day ${day}`, day, knowledge: sig.knowledge, confidence: sig.confidence })
  }

  return {
    summary: summaryBy[readiness],
    strengths: strengthSlice.map((s) => s.point),
    gaps: gapSlice.map((g) => g.point),
    next: nextMap[readiness],
    readiness,
    coverageDays,
    strengthDetails: strengthSlice,
    gapDetails: gapSlice,
    dayDepth: buildDayDepth(session),
    topicSignals,
  }
}

function wrapUpBlockedReply(session: SessionState): InterviewResponse {
  const coverage = coverageFrom(session)
  const current = session.script[session.turn]
  const needQ = Math.max(0, MIN_QUESTIONS - coverage.questionsAsked)
  const needD = Math.max(0, MIN_DAYS - coverage.daysCovered)

  const parts: string[] = [
    "We're not ready to wrap up yet — feedback needs minimum coverage first.",
  ]
  if (coverage.blockers?.length) {
    parts.push(`Right now: ${coverage.blockers.join('; ')}.`)
  }
  if (needQ > 0 && needD > 0) {
    parts.push(
      `Keep going for roughly ${needQ} more question${needQ === 1 ? '' : 's'} and ${needD} more curriculum day${needD === 1 ? '' : 's'}.`,
    )
  } else if (needQ > 0) {
    parts.push(
      `Keep going for roughly ${needQ} more question${needQ === 1 ? '' : 's'}.`,
    )
  } else if (needD > 0) {
    parts.push(
      `We still need ${needD} more curriculum day${needD === 1 ? '' : 's'} in the conversation.`,
    )
  }
  if (current) {
    parts.push(
      `Let's stay with Day ${current.day} (${current.dayTitle}) — when you're ready, answer the open question above (or ask me to repeat it).`,
    )
  }

  return {
    reply: parts.join(' '),
    done: false,
    meta: {
      curriculumDay: current?.day,
      dayTitle: current?.dayTitle,
      questionNumber: coverage.questionsAsked,
      coverage,
      coverageDays: [...new Set(session.touchedDays)],
    },
  }
}

/**
 * In-memory mock of POST /api/interview.
 * Wired through src/api/client.ts — flip VITE_API_URL to hit the real backend.
 */
export async function mockInterview(
  body: InterviewRequest,
): Promise<InterviewResponse> {
  await delay(550 + Math.random() * 750)

  const { sessionId, candidate, message, action } = body

  if (candidate) {
    const script = buildScript(candidate)
    const session: SessionState = {
      candidate,
      turn: 0,
      followUpsUsed: 0,
      touchedDays: [],
      questionsAsked: 0,
      script,
      answers: [],
      dayDepth: new Map(),
      topicSignals: new Map(),
    }
    const first = script[0]
    noteQuestion(session, first.day)
    sessions.set(sessionId, session)
    const dayInfo = getCurriculumDayInfo(first.day)
    const deepDive = dayInfo
      ? { day: first.day, title: dayInfo.title, tools: dayInfo.tools, objectives: dayInfo.objectives }
      : { day: first.day, title: first.dayTitle }

    return {
      reply: `Welcome, ${candidate.member.name}. I'll interview you on what you built across the AI Cohort — expect follow-ups, not a quiz. ${first.question}`,
      done: false,
      meta: {
        curriculumDay: first.day,
        dayTitle: first.dayTitle,
        questionNumber: 1,
        coverage: coverageFrom(session),
        coverageDays: [first.day],
        deepDive,
        interviewerInsight: buildInterviewerInsight({
          topic: first.dayTitle,
          reason: 'Opening question grounded in the candidate cohort work',
          signal: 'Partial',
          questionType: 'Implementation',
        }),
      },
    }
  }

  const session = sessions.get(sessionId)
  if (!session) {
    return {
      reply:
        'No active interview session. Please start again from the landing page.',
      done: true,
      feedback: {
        summary: 'Session expired or was never started.',
        strengths: [],
        gaps: ['Missing session state'],
        next: ['Restart the interview with a candidate profile'],
        readiness: 'needs-work',
        coverageDays: [],
        dayDepth: Array.from({ length: 31 }, (_, i) => ({
          day: i + 1,
          depth: 'untouched' as const,
        })),
      },
    }
  }

  if (action === 'wrap_up') {
    const coverage = coverageFrom(session)
    if (!coverage.canWrapUp) {
      return wrapUpBlockedReply(session)
    }

    const feedback = buildFeedback(session)
    sessions.delete(sessionId)
    return {
      reply:
        "Understood — we've hit the minimum coverage bar. I'll wrap here and share structured feedback.",
      done: true,
      feedback,
      meta: {
        questionNumber: session.questionsAsked,
        coverage,
        coverageDays: [...new Set(session.touchedDays)],
      },
    }
  }

  const answer = (message ?? '').trim()
  const current = session.script[session.turn]

  if (current && answer) {
    recordAnswer(session, answer, current.day)
    // update topic signals based on inferred depth and hedging
    const last = session.answers[session.answers.length - 1]
    updateTopicSignal(session, current.day, last.depth, last.text)
  }

  // Analyze the candidate's answer and prefer a follow-up based on concepts/tools they mentioned.
  if (current && answer) {
    const analysis = analyzeAnswerForFollowUp(answer, current.day)
    const coverage = coverageFrom(session)

    // If the candidate mentioned a tool/concept, ask a targeted follow-up tied to it.
    if (analysis.concepts.length > 0 && session.followUpsUsed < 3) {
      session.followUpsUsed += 1
      noteQuestion(session, current.day)
      const mention = analysis.concepts[0]
      const reason = `Follow-up on the candidate's mention of ${mention}`
      const insight = buildInterviewerInsight({
        topic: current.dayTitle,
        reason,
        signal: analysis.signal as any,
        questionType: 'Tradeoff',
      })
      const q = `You mentioned ${mention}. Can you explain why you chose that approach and what trade-offs you considered?`
      return {
        reply: q,
        done: false,
        meta: {
          curriculumDay: current.day,
          dayTitle: current.dayTitle,
          questionNumber: session.questionsAsked,
          coverage,
          coverageDays: [...new Set(session.touchedDays)],
          deepDive: { day: current.day, title: current.dayTitle },
          interviewerInsight: insight,
        },
      }
    }

    // Adaptive: thin answers get one extra probe before advancing
    if (answer.length < 48 && session.followUpsUsed < 2 && current) {
      session.followUpsUsed += 1
      noteQuestion(session, current.day)
      const insight = buildInterviewerInsight({
        topic: current.dayTitle,
        reason: 'Answer was short — request concrete detail',
        signal: 'Weak',
        questionType: 'Clarify',
      })
      return {
        reply: adaptiveNudge(current.day, current.dayTitle),
        done: false,
        meta: {
          curriculumDay: current.day,
          dayTitle: current.dayTitle,
          questionNumber: session.questionsAsked,
          coverage: coverageFrom(session),
          coverageDays: [...new Set(session.touchedDays)],
          deepDive: { day: current.day, title: current.dayTitle },
          interviewerInsight: insight,
        },
      }
    }

    // Reset follow-up counter for this topic when we decide to move on
    session.followUpsUsed = 0
    session.turn += 1
  }

  if (session.turn >= session.script.length) {
    const feedback = buildFeedback(session)
    const coverage = coverageFrom(session)
    sessions.delete(sessionId)
    return {
      reply:
        'That covers what I needed. Thanks for walking me through your cohort work — I have structured feedback ready for you.',
      done: true,
      feedback,
      meta: {
        questionNumber: session.questionsAsked,
        coverage,
        coverageDays: [...new Set(session.touchedDays)],
      },
    }
  }

  const next = session.script[session.turn]
  noteQuestion(session, next.day)
  const bridge =
    answer.length > 120
      ? 'Good — that gives me a clear picture. '
      : 'Alright, noted. '

  // Prefer referencing a recent concept when bridging
  const recent = session.answers.length ? session.answers[session.answers.length - 1] : null
  const ref = recent ? `You mentioned "${clipQuote(recent.text, 60)}" — ` : ''

  return {
    reply: `${bridge}${ref}${next.question}`,
    done: false,
    meta: {
      curriculumDay: next.day,
      dayTitle: next.dayTitle,
      questionNumber: session.questionsAsked,
      coverage: coverageFrom(session),
      coverageDays: [...new Set(session.touchedDays)],
    },
  }
}
