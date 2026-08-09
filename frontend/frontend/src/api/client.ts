import type {
  Candidate,
  Feedback,
  InterviewRequest,
  InterviewResponse,
} from '../types/interview'
import { mockInterview } from './mockInterview'
import localCandidates from '../data/candidates.json'

/** Friendly, UI-safe API failures. */
export class ApiError extends Error {
  readonly kind: 'network' | 'http' | 'malformed' | 'unknown'
  readonly status?: number

  constructor(
    message: string,
    kind: ApiError['kind'] = 'unknown',
    status?: number,
  ) {
    super(message)
    this.name = 'ApiError'
    this.kind = kind
    this.status = status
  }
}

export function friendlyApiMessage(err: unknown): string {
  if (err instanceof ApiError) {
    switch (err.kind) {
      case 'network':
        return 'We couldn’t reach the interview service. Check your connection and try again.'
      case 'http':
        return 'The interview service had a problem. Please try again in a moment.'
      case 'malformed':
        return 'The interview service returned an unexpected response. Please try again.'
      default:
        return err.message || 'Something went wrong. Please try again.'
    }
  }
  if (err instanceof TypeError) {
    return 'We couldn’t reach the interview service. Check your connection and try again.'
  }
  if (err instanceof Error && err.message) return err.message
  return 'Something went wrong. Please try again.'
}

function apiBase(): string | undefined {
  const raw = import.meta.env.VITE_API_URL as string | undefined
  if (!raw?.trim()) return undefined
  return raw.replace(/\/$/, '')
}

function isStringArray(v: unknown): v is string[] {
  return Array.isArray(v) && v.every((x) => typeof x === 'string')
}

/** Validate tech-spec response: reply + done (+ feedback when done). */
export function parseInterviewResponse(data: unknown): InterviewResponse {
  if (!data || typeof data !== 'object') {
    throw new ApiError(
      'Interview response was empty or not an object.',
      'malformed',
    )
  }
  const obj = data as Record<string, unknown>
  if (typeof obj.reply !== 'string' || !obj.reply.trim()) {
    throw new ApiError('Interview response is missing a reply.', 'malformed')
  }
  if (typeof obj.done !== 'boolean') {
    throw new ApiError('Interview response is missing done.', 'malformed')
  }

  let feedback: Feedback | undefined
  if (obj.done) {
    const fb = obj.feedback
    if (!fb || typeof fb !== 'object') {
      throw new ApiError(
        'Interview finished without feedback.',
        'malformed',
      )
    }
    const f = fb as Record<string, unknown>
    if (typeof f.summary !== 'string') {
      throw new ApiError('Feedback is missing summary.', 'malformed')
    }
    if (!isStringArray(f.strengths) || !isStringArray(f.gaps) || !isStringArray(f.next)) {
      throw new ApiError(
        'Feedback must include strengths, gaps, and next as string arrays.',
        'malformed',
      )
    }
    feedback = {
      ...(fb as Feedback),
      summary: f.summary,
      strengths: f.strengths,
      gaps: f.gaps,
      next: f.next,
    }
  }

  return {
    reply: obj.reply,
    done: obj.done,
    feedback,
    meta:
      obj.meta && typeof obj.meta === 'object'
        ? (obj.meta as InterviewResponse['meta'])
        : undefined,
  }
}

function parseCandidatesPayload(data: unknown): Candidate[] {
  if (!data || typeof data !== 'object') {
    throw new ApiError('Candidates response was malformed.', 'malformed')
  }
  const list = (data as { candidates?: unknown }).candidates
  if (!Array.isArray(list) || list.length === 0) {
    throw new ApiError('No candidate profiles were returned.', 'malformed')
  }
  for (const c of list) {
    if (!c || typeof c !== 'object') {
      throw new ApiError('A candidate profile was malformed.', 'malformed')
    }
    const m = (c as Candidate).member
    if (!m?.id || !m?.name) {
      throw new ApiError('A candidate is missing member id/name.', 'malformed')
    }
  }
  return list as Candidate[]
}

async function fetchJson(url: string, init?: RequestInit): Promise<unknown> {
  let res: Response
  try {
    res = await fetch(url, init)
  } catch {
    throw new ApiError(
      'Network request failed.',
      'network',
    )
  }
  if (!res.ok) {
    throw new ApiError(
      `HTTP ${res.status}`,
      'http',
      res.status,
    )
  }
  try {
    return await res.json()
  } catch {
    throw new ApiError('Response was not valid JSON.', 'malformed', res.status)
  }
}

/**
 * Load candidate profiles.
 * Mock: local JSON with a short delay (skeleton-friendly).
 * Real: GET {VITE_API_URL}/api/candidates when Person A exposes it;
 * falls back to local JSON if that route 404s.
 */
export async function fetchCandidates(): Promise<Candidate[]> {
  const base = apiBase()

  if (base) {
    try {
      const data = await fetchJson(`${base}/api/candidates`)
      return parseCandidatesPayload(data)
    } catch (err) {
      // Backend may only expose /api/interview — use bundled profiles.
      if (err instanceof ApiError && (err.kind === 'http' || err.kind === 'network')) {
        const local = localCandidates as { candidates: Candidate[] }
        return local.candidates
      }
      throw err
    }
  }

  await new Promise((r) => setTimeout(r, 650))
  return parseCandidatesPayload(localCandidates)
}

/**
 * POST /api/interview — tech-spec request/response only.
 * Uses mock when VITE_API_URL is unset (current default).
 */
export async function postInterview(
  body: InterviewRequest,
): Promise<InterviewResponse> {
  const base = apiBase()

  // Spec payloads only — never send UI-only fields to a future real backend
  // except action, which our mock understands for wrap-up.
  const payload: InterviewRequest = {
    sessionId: body.sessionId,
    ...(body.candidate ? { candidate: body.candidate } : {}),
    ...(body.message !== undefined ? { message: body.message } : {}),
    ...(body.action ? { action: body.action } : {}),
  }

  if (!base) {
    const raw = await mockInterview(payload)
    return parseInterviewResponse(raw)
  }

  const data = await fetchJson(`${base}/api/interview`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  return parseInterviewResponse(data)
}
