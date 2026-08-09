/**
 * Fake token stream for interviewer replies until the API supports SSE/streaming.
 * Calls `onChunk` with the growing string; resolves with the full text.
 */
export async function streamText(
  full: string,
  onChunk: (partial: string) => void,
  opts?: { signal?: AbortSignal; charsPerTick?: number; tickMs?: number },
): Promise<string> {
  const charsPerTick = opts?.charsPerTick ?? (2 + Math.floor(Math.random() * 3))
  const tickMs = opts?.tickMs ?? 16
  let i = 0
  onChunk('')

  while (i < full.length) {
    if (opts?.signal?.aborted) {
      onChunk(full)
      return full
    }
    // Prefer word-ish boundaries for a more natural cadence
    let next = Math.min(i + charsPerTick, full.length)
    if (next < full.length) {
      const slice = full.slice(i, next + 6)
      const space = slice.search(/[\s—–-]/)
      if (space > 0 && space <= 8) next = i + space + 1
    }
    i = next
    onChunk(full.slice(0, i))
    await new Promise((r) => setTimeout(r, tickMs + Math.random() * 12))
  }

  onChunk(full)
  return full
}

export const THINKING_PHRASES = {
  start: [
    'preparing your first question…',
    'looking over your cohort path…',
    'setting up the interview…',
  ],
  afterAnswer: [
    'reviewing your answer…',
    'following up…',
    'digging into that…',
    'connecting that to the curriculum…',
    'thinking through a follow-up…',
  ],
  wrapUp: [
    'checking coverage requirements…',
    'seeing if we can wrap up…',
    'reviewing what we’ve covered…',
  ],
} as const

export function pickThinkingPhrase(
  kind: keyof typeof THINKING_PHRASES,
  avoid?: string,
): string {
  const list = THINKING_PHRASES[kind]
  const options = avoid ? list.filter((p) => p !== avoid) : [...list]
  const pool = options.length ? options : [...list]
  return pool[Math.floor(Math.random() * pool.length)]
}
