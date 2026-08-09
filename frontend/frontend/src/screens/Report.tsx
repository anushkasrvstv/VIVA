import { useMemo, useState } from 'react'
import type {
  Candidate,
  ChatMessage,
  CoverageDepth,
  Feedback,
  FeedbackPoint,
  ReadinessLevel,
} from '../types/interview'
import curriculum from '../data/curriculum.json'
import { downloadMarkdown, exportReportPdf } from '../lib/exportReport.ts'

interface ReportProps {
  candidate: Candidate
  feedback: Feedback
  transcript: ChatMessage[]
  onRestart: () => void
}

/* =========================================================
   READINESS CONFIG
========================================================= */

const readinessHero: Record<
  ReadinessLevel,
  {
    label: string
    sub: string
    accent: string
    bg: string
  }
> = {
  strong: {
    label: 'READY',
    sub: 'Strong technical signal — you can walk a senior through what you built.',
    accent: '#22d3ee',
    bg: 'rgba(34,211,238,.08)',
  },
  ready: {
    label: 'READY',
    sub: 'Interview-ready on the cohort stack — keep sharpening production stories.',
    accent: '#22d3ee',
    bg: 'rgba(34,211,238,.08)',
  },
  developing: {
    label: 'CLOSE',
    sub: 'Core ideas are landing — one focused drill cycle away from ready.',
    accent: '#f59e0b',
    bg: 'rgba(245,158,11,.08)',
  },
  'needs-work': {
    label: 'NOT YET',
    sub: 'Gaps would surface quickly in a real screen — prioritize fundamentals next.',
    accent: '#fb7185',
    bg: 'rgba(251,113,133,.08)',
  },
}

/* =========================================================
   COVERAGE STYLE
========================================================= */

const depthStyle: Record<
  CoverageDepth,
  {
    cell: string
    label: string
  }
> = {
  untouched: {
    cell: 'bg-white/[0.035] text-white/20 border-white/[0.05]',
    label: 'Not touched',
  },

  recall: {
    cell: 'bg-cyan-400/[0.12] text-cyan-300 border-cyan-400/10',
    label: 'Recall',
  },

  applied: {
    cell: 'bg-cyan-400 text-[#021016] border-cyan-300/50',
    label: 'Applied',
  },

  systems: {
    cell: 'bg-white text-[#02070c] border-white ring-2 ring-cyan-400',
    label: 'Systems-thinking',
  },
}

/* =========================================================
   CURRICULUM
========================================================= */

const dayTitles = new Map(
  curriculum.days.map(
    (d: { day: number; title: string }) => [
      d.day,
      d.title,
    ],
  ),
)

/* =========================================================
   EVIDENCE CARD
========================================================= */

function EvidenceCard({
  item,
  tone,
}: {
  item: FeedbackPoint
  tone: 'strength' | 'gap'
}) {
  const [open, setOpen] = useState(false)

  const accent =
    tone === 'strength'
      ? 'bg-emerald-400'
      : 'bg-orange-400'

  return (
    <li className="relative pl-5">
      <span
        className={`absolute left-0 top-1 h-full w-[2px] rounded-full ${accent}/40`}
      />

      <p className="text-sm leading-6 text-white/65">
        {item.point}
      </p>

      {item.quote && (
        <div className="mt-3">
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            className="font-mono text-[8px] font-bold uppercase tracking-[0.16em] text-white/25 transition hover:text-cyan-300"
          >
            {open ? 'Hide my answer' : 'Show my answer'}
          </button>

          {open && (
            <blockquote className="mt-3 rounded-lg border border-white/[0.06] bg-white/[0.025] p-3 text-xs italic leading-5 text-white/40">
              “{item.quote}”

              {item.day != null && (
                <span className="mt-2 block font-mono text-[8px] font-bold not-italic uppercase tracking-[0.12em] text-white/20">
                  Day {item.day}
                  {dayTitles.get(item.day)
                    ? ` · ${dayTitles.get(item.day)}`
                    : ''}
                </span>
              )}
            </blockquote>
          )}
        </div>
      )}
    </li>
  )
}

/* =========================================================
   SMALL COMPONENTS
========================================================= */

function InfoRow({
  label,
  value,
}: {
  label: string
  value: string
}) {
  return (
    <div className="flex items-center justify-between gap-4">
      <span className="text-[10px] text-white/25">
        {label}
      </span>

      <span className="text-right text-[10px] font-medium text-white/65">
        {value}
      </span>
    </div>
  )
}

function ScoreRing({
  value,
  label,
}: {
  value: number
  label: string
}) {
  const percentage = Math.max(0, Math.min(100, value))

  return (
    <div className="flex items-center gap-4">
      <div
        className="relative flex h-20 w-20 items-center justify-center rounded-full"
        style={{
          background: `conic-gradient(#22d3ee ${percentage}%, rgba(255,255,255,.06) ${percentage}%)`,
        }}
      >
        <div className="flex h-[62px] w-[62px] items-center justify-center rounded-full bg-[#071018]">
          <span className="text-lg font-semibold text-white">
            {Math.round(value)}
          </span>
        </div>
      </div>

      <div>
        <p className="font-mono text-[8px] uppercase tracking-[0.18em] text-white/25">
          {label}
        </p>

        <p className="mt-1 text-xs text-white/50">
          Overall technical signal
        </p>
      </div>
    </div>
  )
}

/* =========================================================
   REPORT
========================================================= */

export function Report({
  candidate,
  feedback,
  transcript,
  onRestart,
}: ReportProps) {
  const [showTranscript, setShowTranscript] =
    useState(false)

  const [exportOpen, setExportOpen] = useState(false)

  const readiness =
    feedback.readiness ?? 'developing'

  const hero = readinessHero[readiness]

  const strengthItems = useMemo(
    () =>
      feedback.strengthDetails?.length
        ? feedback.strengthDetails
        : feedback.strengths.map((point) => ({
            point,
          })),
    [feedback],
  )

  const gapItems = useMemo(
    () =>
      feedback.gapDetails?.length
        ? feedback.gapDetails
        : feedback.gaps.map((point) => ({
            point,
          })),
    [feedback],
  )

  const depthByDay = useMemo(() => {
    const map = new Map<number, CoverageDepth>()

    for (const d of feedback.dayDepth ?? []) {
      map.set(d.day, d.depth)
    }

    for (const day of feedback.coverageDays ?? []) {
      if (!map.has(day)) {
        map.set(day, 'applied')
      }
    }

    return map
  }, [feedback])

  const days = Array.from(
    { length: 31 },
    (_, i) => i + 1,
  )

  /*
   * Some Feedback types may not contain a score.
   * We safely derive one if it exists.
   */
  const score =
    typeof (feedback as any).score === 'number'
      ? (feedback as any).score
      : typeof (feedback as any).readinessScore ===
          'number'
        ? (feedback as any).readinessScore
        : readiness === 'strong'
          ? 90
          : readiness === 'ready'
            ? 80
            : readiness === 'developing'
              ? 65
              : 45

  return (
    <main className="min-h-svh bg-[#02070c] text-white">
      {/* =====================================================
          BACKGROUND
      ===================================================== */}

      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute left-[15%] top-0 h-[500px] w-[500px] rounded-full bg-cyan-400/[0.025] blur-[130px]" />

        <div className="absolute right-[5%] top-[20%] h-[450px] w-[450px] rounded-full bg-blue-500/[0.02] blur-[130px]" />

        <div
          className="absolute inset-0 opacity-[0.025]"
          style={{
            backgroundImage:
              'linear-gradient(rgba(255,255,255,.5) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,.5) 1px, transparent 1px)',
            backgroundSize: '60px 60px',
          }}
        />
      </div>

      {/* =====================================================
          NAVBAR
      ===================================================== */}

      <header className="relative z-20 border-b border-white/[0.06] bg-[#02070c]/90 backdrop-blur-xl">
        <div className="mx-auto flex h-[70px] max-w-[1400px] items-center justify-between px-5 sm:px-8">
          <div className="flex items-center gap-3">
            <span className="text-2xl font-semibold tracking-[-0.05em]">
              ◇Viva
            </span>

            <span className="h-1.5 w-1.5 rounded-full bg-cyan-400 shadow-[0_0_12px_rgba(34,211,238,.8)]" />

            <span className="hidden font-mono text-[8px] font-bold uppercase tracking-[0.25em] text-cyan-400/60 sm:block">
              AI Cohort Interview Desk
            </span>
          </div>

          <div className="flex items-center gap-2">
            <span className="rounded-lg border border-emerald-400/10 bg-emerald-400/[0.04] px-3 py-1.5 font-mono text-[8px] font-bold uppercase tracking-[0.15em] text-emerald-300/60">
              Interview Complete
            </span>

            <button
              type="button"
              onClick={onRestart}
              className="rounded-lg border border-white/10 bg-white/[0.025] px-3 py-2 text-[9px] font-semibold text-white/45 transition hover:bg-white/[0.05] hover:text-white"
            >
              New Interview
            </button>
          </div>
        </div>
      </header>

      {/* =====================================================
          CONTENT
      ===================================================== */}

      <div className="relative z-10 mx-auto max-w-[1400px] px-4 py-5 sm:px-6 lg:px-8">
        {/* ===================================================
            TOP HERO
        =================================================== */}

        <section
          className="relative overflow-hidden rounded-2xl border border-white/[0.07] p-7 sm:p-10"
          style={{
            background: `linear-gradient(135deg, ${hero.bg}, rgba(255,255,255,.015))`,
          }}
        >
          {/* glow */}

          <div
            className="pointer-events-none absolute -right-20 -top-32 h-80 w-80 rounded-full blur-[100px]"
            style={{
              background: hero.accent,
              opacity: 0.06,
            }}
          />

          <div className="relative grid gap-10 lg:grid-cols-[1fr_360px] lg:items-center">
            {/* LEFT */}

            <div>
              <div className="flex items-center gap-3">
                <span className="flex h-7 w-7 items-center justify-center rounded-md border border-cyan-400/20 bg-cyan-400/[0.05] font-mono text-[9px] font-bold text-cyan-400">
                  04
                </span>

                <span className="font-mono text-[9px] font-bold uppercase tracking-[0.25em] text-cyan-400">
                  Interview Report
                </span>
              </div>

              <p className="mt-8 font-mono text-[9px] font-bold uppercase tracking-[0.2em] text-white/25">
                Interview readiness
              </p>

              <div className="mt-3 flex flex-wrap items-center gap-5">
                <h1
                  className="text-5xl font-semibold tracking-[-0.06em] sm:text-7xl"
                  style={{
                    color: hero.accent,
                  }}
                >
                  {hero.label}
                </h1>

                <span
                  className="rounded-full border px-3 py-1.5 font-mono text-[8px] font-bold uppercase tracking-[0.15em]"
                  style={{
                    borderColor: `${hero.accent}30`,
                    color: hero.accent,
                    background: `${hero.accent}0d`,
                  }}
                >
                  {readiness}
                </span>
              </div>

              <p className="mt-5 max-w-xl text-sm leading-6 text-white/40">
                {hero.sub}
              </p>

              <div className="mt-6 flex flex-wrap items-center gap-3">
                <div className="flex h-9 w-9 items-center justify-center rounded-full border border-cyan-400/20 bg-cyan-400/[0.08] text-[10px] font-bold text-cyan-300">
                  {candidate.member.name
                    .split(' ')
                    .slice(0, 2)
                    .map((x) => x[0])
                    .join('')
                    .toUpperCase()}
                </div>

                <div>
                  <p className="text-xs font-semibold text-white/75">
                    {candidate.member.name}
                  </p>

                  <p className="text-[9px] text-white/25">
                    {candidate.member.jobRole}
                    {candidate.member.yearsExperience >
                      0 &&
                      ` · ${candidate.member.yearsExperience}y experience`}
                  </p>
                </div>
              </div>
            </div>

            {/* SCORE */}

            <div className="rounded-xl border border-white/[0.06] bg-black/20 p-5">
              <ScoreRing
                value={score}
                label="Readiness score"
              />

              <div className="mt-6 border-t border-white/[0.06] pt-5">
                <InfoRow
                  label="Questions answered"
                  value={`${transcript.filter((m) => m.role === 'candidate').length}`}
                />

                <div className="mt-4">
                  <InfoRow
                    label="Curriculum days"
                    value={`${feedback.coverageDays?.length ?? 0} / 31`}
                  />
                </div>

                <div className="mt-4">
                  <InfoRow
                    label="Readiness"
                    value={hero.label}
                  />
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ===================================================
            TOOLBAR
        =================================================== */}

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-lg font-semibold tracking-tight text-white">
              Your report
            </p>

            <p className="mt-1 text-[10px] text-white/25">
              Technical interview analysis based on your answers.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() =>
                setShowTranscript((v) => !v)
              }
              className={`rounded-lg px-4 py-2.5 text-[10px] font-bold transition ${
                showTranscript
                  ? 'bg-cyan-400 text-[#021016]'
                  : 'border border-white/10 bg-white/[0.025] text-white/45 hover:text-white'
              }`}
            >
              {showTranscript
                ? 'Hide transcript'
                : 'Replay transcript'}
            </button>

            <div className="relative">
              <button
                type="button"
                onClick={() =>
                  setExportOpen((v) => !v)
                }
                className="rounded-lg bg-white/[0.07] px-4 py-2.5 text-[10px] font-bold text-white/65 transition hover:bg-white/[0.11] hover:text-white"
              >
                Export ↓
              </button>

              {exportOpen && (
                <div className="absolute right-0 z-30 mt-2 w-44 overflow-hidden rounded-xl border border-white/10 bg-[#0a121a] p-1 shadow-2xl">
                  <button
                    type="button"
                    className="block w-full rounded-lg px-3 py-2.5 text-left text-[10px] font-semibold text-white/55 hover:bg-white/[0.05] hover:text-white"
                    onClick={() => {
                      downloadMarkdown(
                        candidate,
                        feedback,
                        transcript,
                      )
                      setExportOpen(false)
                    }}
                  >
                    Download Markdown
                  </button>

                  <button
                    type="button"
                    className="block w-full rounded-lg px-3 py-2.5 text-left text-[10px] font-semibold text-white/55 hover:bg-white/[0.05] hover:text-white"
                    onClick={() => {
                      exportReportPdf(
                        candidate,
                        feedback,
                        transcript,
                      )
                      setExportOpen(false)
                    }}
                  >
                    Export PDF
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* ===================================================
            SUMMARY
        =================================================== */}

        <section className="mt-6 rounded-2xl border border-white/[0.07] bg-[#050c13] p-6 sm:p-8">
          <div className="flex items-center gap-3">
            <span className="font-mono text-[9px] font-bold uppercase tracking-[0.2em] text-cyan-400">
              Interviewer Summary
            </span>

            <span className="h-px flex-1 bg-white/[0.05]" />
          </div>

          <p className="mt-5 max-w-4xl text-sm leading-7 text-white/50">
            {feedback.summary}
          </p>
        </section>

        {/* ===================================================
            COVERAGE
        =================================================== */}

        <section className="mt-4 rounded-2xl border border-white/[0.07] bg-[#050c13] p-6 sm:p-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="font-mono text-[9px] font-bold uppercase tracking-[0.2em] text-cyan-400">
                Coverage Depth
              </p>

              <p className="mt-2 text-xs text-white/25">
                How deep the interview went across the 31-day curriculum.
              </p>
            </div>

            <span className="font-mono text-[9px] text-white/20">
              {feedback.coverageDays?.length ?? 0} / 31 DAYS
            </span>
          </div>

          {/* DAYS */}

          <div className="mt-6 grid grid-cols-7 gap-1.5 sm:grid-cols-10 md:grid-cols-[repeat(16,minmax(0,1fr))]">
            {days.map((day) => {
              const depth =
                depthByDay.get(day) ?? 'untouched'

              const title =
                dayTitles.get(day) ?? `Day ${day}`

              const style = depthStyle[depth]

              return (
                <div
                  key={day}
                  title={`Day ${day}: ${title} — ${style.label}`}
                  className={`flex aspect-square items-center justify-center rounded-md border text-[9px] font-bold transition hover:scale-105 ${style.cell}`}
                >
                  {day}
                </div>
              )
            })}
          </div>

          {/* LEGEND */}

          <div className="mt-6 flex flex-wrap gap-x-5 gap-y-2">
            {(Object.keys(depthStyle) as CoverageDepth[]).map(
              (depth) => (
                <div
                  key={depth}
                  className="flex items-center gap-2"
                >
                  <span
                    className={`h-2.5 w-2.5 rounded-sm border ${depthStyle[depth].cell}`}
                  />

                  <span className="text-[9px] text-white/30">
                    {depthStyle[depth].label}
                  </span>
                </div>
              ),
            )}
          </div>
        </section>

        {/* ===================================================
            STRENGTHS + GAPS
        =================================================== */}

        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          {/* STRENGTHS */}

          <section className="rounded-2xl border border-white/[0.07] bg-[#050c13] p-6 sm:p-8">
            <div className="flex items-center gap-3">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />

              <p className="font-mono text-[9px] font-bold uppercase tracking-[0.2em] text-emerald-300">
                Strengths
              </p>
            </div>

            <ul className="mt-6 space-y-6">
              {strengthItems.length ? (
                strengthItems.map((item) => (
                  <EvidenceCard
                    key={item.point}
                    item={item}
                    tone="strength"
                  />
                ))
              ) : (
                <li className="text-xs text-white/25">
                  No strength details available.
                </li>
              )}
            </ul>
          </section>

          {/* GAPS */}

          <section className="rounded-2xl border border-white/[0.07] bg-[#050c13] p-6 sm:p-8">
            <div className="flex items-center gap-3">
              <span className="h-2 w-2 rounded-full bg-orange-400" />

              <p className="font-mono text-[9px] font-bold uppercase tracking-[0.2em] text-orange-300">
                Growth Areas
              </p>
            </div>

            <ul className="mt-6 space-y-6">
              {gapItems.length ? (
                gapItems.map((item) => (
                  <EvidenceCard
                    key={item.point}
                    item={item}
                    tone="gap"
                  />
                ))
              ) : (
                <li className="text-xs text-white/25">
                  No growth areas available.
                </li>
              )}
            </ul>
          </section>
        </div>

        {/* ===================================================
            NEXT STEPS
        =================================================== */}

        <section className="mt-4 rounded-2xl border border-white/[0.07] bg-[#050c13] p-6 sm:p-8">
          <div className="flex items-center gap-3">
            <p className="font-mono text-[9px] font-bold uppercase tracking-[0.2em] text-cyan-400">
              What To Do Next
            </p>

            <span className="h-px flex-1 bg-white/[0.05]" />
          </div>

          <ol className="mt-6 space-y-3">
            {feedback.next.map((next, index) => (
              <li
                key={next}
                className="flex gap-4 rounded-xl border border-white/[0.05] bg-white/[0.02] p-4"
              >
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-cyan-400/[0.08] font-mono text-[9px] font-bold text-cyan-300">
                  {String(index + 1).padStart(2, '0')}
                </span>

                <p className="pt-1 text-xs leading-5 text-white/50">
                  {next}
                </p>
              </li>
            ))}
          </ol>
        </section>

        {/* ===================================================
            TRANSCRIPT
        =================================================== */}

        {showTranscript && (
          <section className="mt-4 rounded-2xl border border-white/[0.07] bg-[#050c13] p-6 sm:p-8">
            <div className="flex items-center gap-3">
              <p className="font-mono text-[9px] font-bold uppercase tracking-[0.2em] text-cyan-400">
                Full Transcript
              </p>

              <span className="h-px flex-1 bg-white/[0.05]" />
            </div>

            <div className="mt-6 space-y-5">
              {transcript.map((message) =>
                message.role === 'interviewer' ? (
                  <div
                    key={message.id}
                    className="max-w-[90%]"
                  >
                    <div className="mb-2 flex items-center gap-2">
                      <span className="h-5 w-5 rounded-full bg-cyan-400/10 text-center text-[9px] leading-5 text-cyan-300">
                        AI
                      </span>

                      <span className="font-mono text-[8px] font-bold uppercase tracking-[0.14em] text-cyan-300/50">
                        Interviewer
                      </span>

                      {message.meta?.curriculumDay !=
                        null && (
                        <span className="font-mono text-[8px] text-white/20">
                          Day {message.meta.curriculumDay}
                        </span>
                      )}
                    </div>

                    <div className="rounded-xl rounded-tl-sm border border-white/[0.06] bg-white/[0.025] px-4 py-3">
                      <p className="whitespace-pre-wrap text-xs leading-6 text-white/50">
                        {message.content}
                      </p>
                    </div>
                  </div>
                ) : (
                  <div
                    key={message.id}
                    className="ml-auto max-w-[90%]"
                  >
                    <div className="mb-2 flex justify-end">
                      <span className="font-mono text-[8px] font-bold uppercase tracking-[0.14em] text-white/25">
                        You
                      </span>
                    </div>

                    <div className="rounded-xl rounded-tr-sm border border-cyan-400/10 bg-cyan-400/[0.06] px-4 py-3">
                      <p className="whitespace-pre-wrap text-xs leading-6 text-white/60">
                        {message.content}
                      </p>
                    </div>
                  </div>
                ),
              )}
            </div>
          </section>
        )}

        {/* ===================================================
            BOTTOM ACTION
        =================================================== */}

        <section className="mt-6 flex flex-col items-center justify-between gap-5 rounded-2xl border border-white/[0.07] bg-[#050c13] p-6 sm:flex-row sm:p-8">
          <div>
            <p className="text-sm font-semibold text-white/75">
              Ready for another interview?
            </p>

            <p className="mt-1 text-[10px] text-white/25">
              Pick another candidate and continue practicing.
            </p>
          </div>

          <button
            type="button"
            onClick={onRestart}
            className="group flex items-center gap-3 rounded-xl bg-cyan-400 px-5 py-3 text-xs font-bold text-[#021016] transition hover:bg-cyan-300"
          >
            Interview Another Candidate

            <span className="transition-transform group-hover:translate-x-1">
              →
            </span>
          </button>
        </section>

        {/* FOOTER */}

        <footer className="flex flex-col items-center justify-between gap-2 px-2 py-7 sm:flex-row">
          <p className="font-mono text-[8px] uppercase tracking-[0.2em] text-white/15">
            VIVA · AI COHORT INTERVIEW DESK
          </p>

          <p className="text-[9px] text-white/15">
            Your interview data is private and secure
          </p>
        </footer>
      </div>
    </main>
  )
}