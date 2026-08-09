export interface Mission {
  day: number
  title: string
  passed?: boolean
  attempts?: number
  skipped?: boolean
}

export interface CandidateMember {
  id: string
  name: string
  jobRole: string
  yearsExperience: number
  education: string
  status: string
}

export interface CandidateSignals {
  commitDays: number
  missionsCompleted: number
  missionsFirstTry: number
}

export interface Candidate {
  member: CandidateMember
  missions: Mission[]
  signals: CandidateSignals
}

export type ReadinessLevel = 'strong' | 'ready' | 'developing' | 'needs-work'

/** Depth reached on a curriculum day during the interview. */
export type CoverageDepth = 'untouched' | 'recall' | 'applied' | 'systems'

export interface FeedbackPoint {
  point: string
  /** Candidate answer excerpt this point is grounded in. */
  quote?: string
  day?: number
}

export interface DayDepth {
  day: number
  depth: CoverageDepth
}

/** Matches technical-spec.md feedback shape, plus UI-friendly extensions. */
export interface Feedback {
  summary: string
  strengths: string[]
  gaps: string[]
  next: string[]
  readiness?: ReadinessLevel
  /** Curriculum days probed during this interview (for coverage map). */
  coverageDays?: number[]
  /** Strengths with transcript evidence. */
  strengthDetails?: FeedbackPoint[]
  /** Growth areas with transcript evidence. */
  gapDetails?: FeedbackPoint[]
  /** Per-day depth for the 31-day coverage strip. */
  dayDepth?: DayDepth[]
  /** Per-topic knowledge + confidence summary used for the final report. */
  topicSignals?: Array<{
    topic: string
    day?: number
    knowledge: 'Weak' | 'Partial' | 'Strong'
    confidence: 'Low' | 'Medium' | 'High'
  }>
}

export interface CoverageProgress {
  questionsAsked: number
  minQuestions: number
  daysCovered: number
  minDays: number
  canWrapUp: boolean
  /** Human-readable reasons wrap-up isn’t allowed yet. */
  blockers?: string[]
}

export interface InterviewMeta {
  curriculumDay?: number
  dayTitle?: string
  questionNumber?: number
  coverage?: CoverageProgress
  /** Curriculum days touched so far (UI progress). */
  coverageDays?: number[]
  /** Deep dive project extracted at session start. */
  deepDive?: {
    day: number
    title: string
    tools?: string[]
    objectives?: string[]
  }
  /** Safe, structured interviewer decision metadata for the UI. */
  interviewerInsight?: {
    topic: string
    reason: string
    signal: 'Weak' | 'Partial' | 'Strong'
    difficulty: 'Easy' | 'Medium' | 'Hard'
    questionType: 'Why' | 'How' | 'Tradeoff' | 'Implementation' | 'Clarify'
  }
}

export interface InterviewRequest {
  sessionId: string
  candidate?: Candidate
  message?: string
  /** Ask the agent to end early (still subject to min coverage). */
  action?: 'wrap_up'
}

export interface InterviewResponse {
  reply: string
  done: boolean
  feedback?: Feedback
  /** Optional progress hints — not in the minimal spec, safe for UI. */
  meta?: InterviewMeta
}

export type ChatRole = 'interviewer' | 'candidate'

export interface ChatMessage {
  id: string
  role: ChatRole
  content: string
  meta?: InterviewMeta
  streaming?: boolean
}

export type AppScreen = 'landing' | 'interview' | 'report'

export type ThinkingKind = 'start' | 'afterAnswer' | 'wrapUp'
