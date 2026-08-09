/**
 * End-to-end mock interview: start → 8+ answers across 4+ days → feedback.
 * Run: npx tsx scripts/e2e-mock.ts
 */
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { mockInterview } from '../src/api/mockInterview.ts'
import { parseInterviewResponse } from '../src/api/client.ts'
import type { Candidate } from '../src/types/interview.ts'

const __dirname = dirname(fileURLToPath(import.meta.url))
const raw = JSON.parse(
  readFileSync(join(__dirname, '../src/data/candidates.json'), 'utf8'),
) as { candidates: Candidate[] }

const candidate = raw.candidates[0]
const sessionId = `e2e-${Date.now()}`

const richAnswer = (dayHint: string) =>
  `I built and implemented this on ${dayHint}. We used embeddings and a vector store for retrieval, then an API for generation. The main trade-off was latency vs recall — we added hybrid search and monitored production failure modes, cost, and rollback.`

async function main() {
  console.log('E2E mock · candidate:', candidate.member.name)

  let res = parseInterviewResponse(
    await mockInterview({ sessionId, candidate }),
  )
  console.log('Q1:', res.reply.slice(0, 100) + '…')
  if (res.done) throw new Error('Interview ended too early')

  const days = new Set<number>()
  if (res.meta?.curriculumDay) days.add(res.meta.curriculumDay)
  let turns = 0
  let questionsFromMeta = res.meta?.questionNumber ?? 1

  while (!res.done && turns < 20) {
    turns += 1
    const day = res.meta?.curriculumDay ?? turns
    res = parseInterviewResponse(
      await mockInterview({
        sessionId,
        message: richAnswer(`day ${day}`),
      }),
    )
    if (res.meta?.curriculumDay) days.add(res.meta.curriculumDay)
    if (res.meta?.questionNumber)
      questionsFromMeta = Math.max(questionsFromMeta, res.meta.questionNumber)
    console.log(
      `Turn ${turns} · day ${res.meta?.curriculumDay ?? '?'} · done=${res.done} · ${res.reply.slice(0, 80)}…`,
    )
  }

  if (!res.done || !res.feedback) {
    throw new Error('Interview did not complete with feedback')
  }

  const fb = res.feedback
  const covered = new Set(fb.coverageDays ?? [])
  console.log('\n--- Report ---')
  console.log('summary:', fb.summary.slice(0, 120) + '…')
  console.log('strengths:', fb.strengths.length, 'gaps:', fb.gaps.length, 'next:', fb.next.length)
  console.log('coverage days:', [...covered].sort((a, b) => a - b).join(', '))
  console.log('unique days in session meta:', [...days].sort((a, b) => a - b).join(', '))
  console.log('questions (meta peak):', questionsFromMeta, '· turns answered:', turns)

  if (turns < 8 && questionsFromMeta < 8) {
    throw new Error(`Expected ≥8 questions, got turns=${turns} meta=${questionsFromMeta}`)
  }
  if (days.size < 4 && covered.size < 4) {
    throw new Error(`Expected ≥4 curriculum days, got metaDays=${days.size} coverage=${covered.size}`)
  }
  if (!fb.summary || !fb.strengths.length || !fb.gaps.length || !fb.next.length) {
    throw new Error('Feedback missing required tech-spec fields')
  }

  console.log('\nE2E PASS')
}

main().catch((err) => {
  console.error('\nE2E FAIL', err)
  process.exit(1)
})
