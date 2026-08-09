import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from 'react'

import { THINKING_PHRASES } from '../lib/streamText'
import curriculumData from '../data/curriculum.json'

import type {
  ChatMessage,
  InterviewMeta,
} from '../types/interview'

interface InterviewScreenProps {
  candidateName: string
  messages: ChatMessage[]
  waiting: boolean
  streaming: boolean
  thinkingPhrase: string | null
  progress: InterviewMeta | null
  onSend: (text: string) => void
  onWrapUp: () => void
  onAbort: () => void
}

const ALL_THINKING = [
  ...THINKING_PHRASES.start,
  ...THINKING_PHRASES.afterAnswer,
  ...THINKING_PHRASES.wrapUp,
]

export function InterviewScreen({
  candidateName,
  messages,
  waiting,
  streaming,
  thinkingPhrase,
  progress,
  onSend,
  onWrapUp,
  onAbort,
}: InterviewScreenProps) {
  const [draft, setDraft] = useState('')
  const [liveThinking, setLiveThinking] = useState<string | null>(null)

  const bottomRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  const inputLocked = waiting || streaming

  const contentSignature = messages
    .map((m) => `${m.id}-${m.content.length}`)
    .join(',')

  const shownThinking = liveThinking ?? thinkingPhrase

  /*
   * ------------------------------------------------------------
   * THINKING ANIMATION
   * ------------------------------------------------------------
   */

  useEffect(() => {
    if (!waiting) {
      setLiveThinking(null)
      return
    }

    setLiveThinking(thinkingPhrase)

    const id = window.setInterval(() => {
      setLiveThinking((prev) => {
        const pool = ALL_THINKING.filter((p) => p !== prev)

        return (
          pool[Math.floor(Math.random() * pool.length)] ??
          prev
        )
      })
    }, 2600)

    return () => window.clearInterval(id)
  }, [waiting, thinkingPhrase])

  /*
   * ------------------------------------------------------------
   * AUTO SCROLL
   * ------------------------------------------------------------
   */

  useEffect(() => {
    bottomRef.current?.scrollIntoView({
      behavior: streaming ? 'auto' : 'smooth',
      block: 'end',
    })
  }, [contentSignature, waiting, streaming, shownThinking])

  /*
   * ------------------------------------------------------------
   * AUTO FOCUS
   * ------------------------------------------------------------
   */

  useEffect(() => {
    if (!inputLocked) {
      inputRef.current?.focus()
    }
  }, [inputLocked])

  /*
   * ------------------------------------------------------------
   * SEND MESSAGE
   * ------------------------------------------------------------
   */

  function submit(e?: FormEvent) {
    e?.preventDefault()

    const text = draft.trim()

    if (!text || inputLocked) return

    setDraft('')
    onSend(text)
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      submit()
    }
  }

  /*
   * ------------------------------------------------------------
   * PROGRESS DATA
   * ------------------------------------------------------------
   */

  const dayLabel = progress?.curriculumDay
    ? `Day ${progress.curriculumDay}${
        progress.dayTitle ? ` · ${progress.dayTitle}` : ''
      }`
    : 'Finding focus'

  const questionNumber = progress?.questionNumber ?? 0

  const qLabel = questionNumber
    ? `Q ${questionNumber} / 8+`
    : 'Opening'

  const coverage = progress?.coverage

  const coveredDays = progress?.coverageDays ?? []

  const coveredDayInfo = coveredDays.map((day) => {
    const info = (curriculumData as any).days.find(
      (item: any) => item.day === day,
    )

    return {
      day,
      title: info?.title,
    }
  })

  const completedQuestions = coverage?.questionsAsked ?? 0
  const minimumQuestions = coverage?.minQuestions ?? 8

  const completedDays = coveredDays.length
  const minimumDays = coverage?.minDays ?? 4

  const questionProgress = Math.min(
    (completedQuestions / minimumQuestions) * 100,
    100,
  )

  const dayProgress = Math.min(
    (completedDays / minimumDays) * 100,
    100,
  )

  const interviewerInsight = progress?.interviewerInsight

  /*
   * ------------------------------------------------------------
   * RENDER
   * ------------------------------------------------------------
   */

  return (
    <div className="min-h-svh w-full bg-[#02070c] text-paper">
      {/* ======================================================
          TOP HEADER
          ====================================================== */}

      <header className="sticky top-0 z-30 border-b border-white/[0.07] bg-[#03090f]/95 backdrop-blur-xl">
        <div className="mx-auto flex h-[68px] max-w-[1500px] items-center justify-between px-4 sm:px-6 lg:px-8">
          {/* LOGO */}

          <div className="flex min-w-0 items-center gap-3">
            <div className="flex items-center gap-2">
              <span className="text-xl font-semibold tracking-[-0.04em] text-white">
                ◇Viva
              </span>

              <span className="hidden h-1 w-1 rounded-full bg-cyan-400 sm:block" />

              <span className="hidden font-mono text-[9px] font-bold uppercase tracking-[0.28em] text-cyan-400 sm:block">
                AI Cohort Interview Desk
              </span>
            </div>

            <span className="hidden text-white/20 sm:block">/</span>

            <div className="hidden items-center gap-2 md:flex">
              <span className="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_12px_rgba(52,211,153,.8)]" />

              <span className="text-xs text-white/55">
                {candidateName}
              </span>

              <span className="rounded-full border border-emerald-400/20 bg-emerald-400/10 px-2 py-0.5 text-[9px] font-bold uppercase tracking-wider text-emerald-400">
                Live
              </span>
            </div>
          </div>

          {/* HEADER RIGHT */}

          <div className="flex items-center gap-2">
            <div className="hidden rounded-xl border border-cyan-400/15 bg-cyan-400/[0.04] px-3 py-2 text-[10px] font-mono uppercase tracking-[0.2em] text-cyan-300/80 sm:block">
              {dayLabel}
            </div>

            <button
              type="button"
              onClick={onWrapUp}
              disabled={inputLocked}
              className="rounded-lg border border-red-400/30 bg-red-400/[0.03] px-3 py-2 text-[10px] font-semibold uppercase tracking-[0.15em] text-red-300 transition hover:border-red-400/60 hover:bg-red-400/10 disabled:cursor-not-allowed disabled:opacity-40"
            >
              End Interview
            </button>

            <button
              type="button"
              onClick={onAbort}
              className="flex h-9 w-9 items-center justify-center rounded-lg border border-white/10 bg-white/[0.03] text-white/50 transition hover:border-white/20 hover:bg-white/[0.06] hover:text-white"
              aria-label="Exit interview"
            >
              ×
            </button>
          </div>
        </div>
      </header>

      {/* ======================================================
          MAIN LAYOUT
          ====================================================== */}

      <div className="mx-auto grid min-h-[calc(100vh-68px)] max-w-[1500px] lg:grid-cols-[250px_minmax(0,1fr)_285px]">
        {/* ==================================================
            LEFT SIDEBAR
            ================================================== */}

        <aside className="hidden border-r border-white/[0.06] bg-[#030a10] lg:block">
          <div className="sticky top-[68px] flex max-h-[calc(100vh-68px)] flex-col gap-4 overflow-y-auto p-4">
            {/* CANDIDATE PROFILE */}

            <div className="rounded-xl border border-white/[0.07] bg-[#071018] p-4">
              <p className="mb-4 font-mono text-[9px] font-bold uppercase tracking-[0.24em] text-cyan-400/70">
                Candidate Profile
              </p>

              <div className="flex items-center gap-3">
                <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-cyan-400/30 bg-cyan-400/10 text-sm font-bold text-cyan-300">
                  {getInitials(candidateName)}
                </div>

                <div className="min-w-0">
                  <h2 className="truncate text-sm font-semibold text-white">
                    {candidateName}
                  </h2>

                  <p className="mt-1 text-[10px] text-white/40">
                    AI Cohort Candidate
                  </p>

                  <div className="mt-2 flex items-center gap-1.5">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />

                    <span className="text-[9px] uppercase tracking-wider text-emerald-400">
                      Interviewing
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* COHORT PROGRESS */}

            <div className="rounded-xl border border-white/[0.07] bg-[#071018] p-4">
              <div className="flex items-center justify-between">
                <p className="font-mono text-[9px] font-bold uppercase tracking-[0.24em] text-cyan-400/70">
                  Cohort Progress
                </p>

                <span className="font-mono text-[10px] text-cyan-300">
                  {completedDays} / {minimumDays}
                </span>
              </div>

              <div className="mt-4">
                <div className="mb-2 flex justify-between text-[10px] text-white/45">
                  <span>Questions</span>
                  <span>
                    {completedQuestions}/{minimumQuestions}
                  </span>
                </div>

                <ProgressBar value={questionProgress} />
              </div>

              <div className="mt-4">
                <div className="mb-2 flex justify-between text-[10px] text-white/45">
                  <span>Curriculum days</span>
                  <span>
                    {completedDays}/{minimumDays}
                  </span>
                </div>

                <ProgressBar value={dayProgress} />
              </div>
            </div>

            {/* COMPLETED DAYS */}

            <div className="rounded-xl border border-white/[0.07] bg-[#071018] p-4">
              <div className="mb-4 flex items-center justify-between">
                <p className="font-mono text-[9px] font-bold uppercase tracking-[0.24em] text-cyan-400/70">
                  Completed Days
                </p>

                <span className="text-[9px] text-white/30">
                  {completedDays}
                </span>
              </div>

              <div className="space-y-1">
                {coveredDayInfo.length > 0 ? (
                  coveredDayInfo.map((item) => (
                    <div
                      key={item.day}
                      className="group flex items-center gap-3 rounded-lg px-2 py-2.5 transition hover:bg-white/[0.03]"
                    >
                      <div className="flex h-6 w-6 items-center justify-center rounded-md border border-emerald-400/20 bg-emerald-400/[0.06] text-[9px] font-mono text-emerald-400">
                        ✓
                      </div>

                      <div className="min-w-0">
                        <p className="text-[10px] font-medium text-white/75">
                          Day {item.day}
                        </p>

                        {item.title && (
                          <p className="truncate text-[9px] text-white/35">
                            {item.title}
                          </p>
                        )}
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="rounded-lg border border-dashed border-white/10 px-3 py-5 text-center text-[10px] text-white/30">
                    No curriculum days completed yet
                  </div>
                )}
              </div>
            </div>

            {/* CURRENT DAY */}

            <div className="rounded-xl border border-cyan-400/15 bg-cyan-400/[0.025] p-4">
              <p className="font-mono text-[9px] font-bold uppercase tracking-[0.24em] text-cyan-400/70">
                Current Deep Dive
              </p>

              <p className="mt-3 text-xs font-semibold leading-5 text-white/85">
                {progress?.deepDive?.title ?? 'Finding your focus area'}
              </p>

              {progress?.deepDive?.day && (
                <p className="mt-2 font-mono text-[9px] uppercase tracking-wider text-cyan-400/60">
                  Curriculum Day {progress.deepDive.day}
                </p>
              )}
            </div>
          </div>
        </aside>

        {/* ==================================================
            CENTER INTERVIEW
            ================================================== */}

        <main className="flex min-h-[calc(100vh-68px)] min-w-0 flex-col bg-[#040b12]">
          {/* INTERVIEW TITLE BAR */}

          <div className="flex min-h-[70px] items-center justify-between border-b border-white/[0.06] px-4 sm:px-6">
            <div>
              <p className="font-mono text-[9px] font-bold uppercase tracking-[0.24em] text-cyan-400/60">
                Interview Conversation
              </p>

              <h1 className="mt-1 text-sm font-semibold text-white">
                {progress?.dayTitle ?? 'Technical Deep Dive'}
              </h1>
            </div>

            <div className="flex items-center gap-2">
              <span className="rounded-full border border-cyan-400/20 bg-cyan-400/[0.06] px-3 py-1.5 font-mono text-[9px] uppercase tracking-wider text-cyan-300">
                {qLabel}
              </span>

              <span className="hidden rounded-full border border-white/10 bg-white/[0.03] px-3 py-1.5 font-mono text-[9px] uppercase tracking-wider text-white/45 sm:block">
                Day {progress?.curriculumDay ?? '—'} / 4+
              </span>
            </div>
          </div>

          {/* MESSAGE AREA */}

          <div className="flex min-h-0 flex-1 flex-col">
            <div className="flex-1 overflow-y-auto px-4 py-6 sm:px-6 lg:px-8">
              <div className="mx-auto max-w-4xl space-y-5">
                {messages.length === 0 && (
                  <EmptyConversation candidateName={candidateName} />
                )}

                {messages.map((message) => {
                  const isInterviewer =
                    message.role === 'interviewer'

                  const metaTopic =
                    message.meta?.interviewerInsight?.topic ??
                    message.meta?.dayTitle

                  return (
                    <MessageBubble
                      key={message.id}
                      message={message}
                      isInterviewer={isInterviewer}
                      candidateName={candidateName}
                      metaTopic={metaTopic}
                    />
                  )
                })}

                {/* THINKING */}

                {waiting && (
                  <div className="flex items-start gap-3">
                    <Avatar type="interviewer" />

                    <div className="max-w-[85%] rounded-2xl rounded-tl-sm border border-white/[0.07] bg-[#08131d] px-4 py-3">
                      <div className="mb-2 font-mono text-[8px] uppercase tracking-[0.2em] text-cyan-400/60">
                        Interviewer is thinking
                      </div>

                      <div className="flex items-center gap-2">
                        <TypingDots />

                        <span className="text-xs italic text-white/45">
                          {shownThinking ?? 'Thinking…'}
                        </span>
                      </div>
                    </div>
                  </div>
                )}

                <div ref={bottomRef} />
              </div>
            </div>

            {/* INPUT AREA */}

            <div className="border-t border-white/[0.06] bg-[#03090f] p-4 sm:p-5">
              <form
                onSubmit={submit}
                className="mx-auto max-w-4xl"
              >
                <div className="rounded-xl border border-white/[0.10] bg-[#071018] transition focus-within:border-cyan-400/30 focus-within:shadow-[0_0_30px_rgba(34,211,238,.04)]">
                  <div className="flex items-end gap-3 p-2">
                    <textarea
                      id="candidate-answer"
                      ref={inputRef}
                      value={draft}
                      onChange={(e) => setDraft(e.target.value)}
                      onKeyDown={onKeyDown}
                      disabled={inputLocked}
                      rows={2}
                      placeholder={
                        waiting
                          ? shownThinking ?? 'Interviewer is thinking…'
                          : streaming
                            ? 'Interviewer is speaking…'
                            : 'Answer in your own words…'
                      }
                      className="min-h-[70px] flex-1 resize-none bg-transparent px-3 py-2 text-sm leading-6 text-white outline-none placeholder:text-white/25 disabled:cursor-not-allowed"
                    />

                    <button
                      type="submit"
                      disabled={inputLocked || !draft.trim()}
                      className="mb-1 flex h-10 shrink-0 items-center gap-2 rounded-lg bg-cyan-500 px-4 text-xs font-bold text-[#021016] transition hover:bg-cyan-400 disabled:cursor-not-allowed disabled:opacity-30"
                    >
                      Send
                      <span className="text-base">→</span>
                    </button>
                  </div>

                  <div className="flex items-center justify-between border-t border-white/[0.05] px-4 py-2">
                    <span className="text-[9px] text-white/25">
                      Press Enter to send · Shift + Enter for new line
                    </span>

                    <span className="font-mono text-[8px] uppercase tracking-wider text-cyan-400/40">
                      AI Interview Desk
                    </span>
                  </div>
                </div>
              </form>
            </div>
          </div>
        </main>

        {/* ==================================================
            RIGHT SIDEBAR
            ================================================== */}

        <aside className="hidden border-l border-white/[0.06] bg-[#030a10] xl:block">
          <div className="sticky top-[68px] flex max-h-[calc(100vh-68px)] flex-col gap-4 overflow-y-auto p-4">
            {/* INTERVIEWER INSIGHT */}

            <div className="rounded-xl border border-white/[0.07] bg-[#071018] p-4">
              <div className="flex items-center justify-between">
                <p className="font-mono text-[9px] font-bold uppercase tracking-[0.24em] text-cyan-400/70">
                  Interviewer Insight
                </p>

                <span className="h-2 w-2 rounded-full bg-cyan-400 shadow-[0_0_10px_rgba(34,211,238,.7)]" />
              </div>

              {interviewerInsight ? (
                <div className="mt-5 space-y-4">
                  <InsightRow
                    label="Topic"
                    value={interviewerInsight.topic}
                    highlight
                  />

                  <InsightRow
                    label="Reason"
                    value={interviewerInsight.reason}
                  />

                  <InsightRow
                    label="Signal"
                    value={interviewerInsight.signal}
                  />

                  <InsightRow
                    label="Difficulty"
                    value={interviewerInsight.difficulty}
                  />

                  <InsightRow
                    label="Question Type"
                    value={interviewerInsight.questionType}
                  />
                </div>
              ) : (
                <div className="mt-4 rounded-lg border border-dashed border-white/10 px-3 py-5 text-center text-[10px] leading-5 text-white/30">
                  Interviewer insights will appear as the conversation progresses.
                </div>
              )}
            </div>

            {/* LIVE COVERAGE */}

            <div className="rounded-xl border border-white/[0.07] bg-[#071018] p-4">
              <p className="font-mono text-[9px] font-bold uppercase tracking-[0.24em] text-cyan-400/70">
                Live Coverage
              </p>

              <div className="mt-5 flex items-center justify-center">
                <div className="relative flex h-28 w-28 items-center justify-center rounded-full border border-cyan-400/20 bg-cyan-400/[0.025]">
                  <div className="absolute inset-2 rounded-full border border-cyan-400/10" />

                  <div className="text-center">
                    <p className="font-mono text-2xl font-semibold text-white">
                      {completedQuestions}
                    </p>

                    <p className="text-[9px] uppercase tracking-wider text-white/35">
                      / {minimumQuestions}+
                    </p>
                  </div>
                </div>
              </div>

              <div className="mt-5 space-y-4">
                <CoverageItem
                  label="Questions"
                  value={`${completedQuestions} / ${minimumQuestions}+`}
                  progress={questionProgress}
                />

                <CoverageItem
                  label="Curriculum Days"
                  value={`${completedDays} / ${minimumDays}+`}
                  progress={dayProgress}
                />
              </div>
            </div>

            {/* TODAY'S DEEP DIVE */}

            <div className="rounded-xl border border-white/[0.07] bg-[#071018] p-4">
              <p className="font-mono text-[9px] font-bold uppercase tracking-[0.24em] text-cyan-400/70">
                Today's Deep Dive
              </p>

              <p className="mt-3 text-sm font-semibold leading-5 text-white/85">
                {progress?.deepDive?.title ??
                  progress?.dayTitle ??
                  'Technical Deep Dive'}
              </p>

              {progress?.deepDive?.day && (
                <p className="mt-2 font-mono text-[9px] uppercase tracking-wider text-cyan-400/50">
                  Day {progress.deepDive.day}
                </p>
              )}

              <div className="mt-4 flex flex-wrap gap-2">
                {[
                  'Architecture',
                  'Decisions',
                  'Tradeoffs',
                  'Debugging',
                ].map((item) => (
                  <span
                    key={item}
                    className="rounded-full border border-white/10 bg-white/[0.03] px-2.5 py-1 text-[9px] text-white/45"
                  >
                    {item}
                  </span>
                ))}
              </div>

              {progress?.deepDive?.tools &&
                progress.deepDive.tools.length > 0 && (
                  <div className="mt-4 border-t border-white/[0.06] pt-4">
                    <p className="font-mono text-[8px] uppercase tracking-[0.2em] text-white/30">
                      Tools
                    </p>

                    <div className="mt-2 flex flex-wrap gap-2">
                      {progress.deepDive.tools
                        .slice(0, 4)
                        .map((tool) => (
                          <span
                            key={tool}
                            className="rounded-full border border-cyan-400/10 bg-cyan-400/[0.04] px-2.5 py-1 text-[9px] text-cyan-300/60"
                          >
                            {tool}
                          </span>
                        ))}
                    </div>
                  </div>
                )}
            </div>

            {/* PRIVACY */}

            <div className="mt-auto rounded-lg border border-white/[0.05] bg-white/[0.015] px-3 py-3">
              <div className="flex items-center gap-2 text-[9px] text-white/25">
                <span>♙</span>
                <span>Your interview data is private and secure</span>
              </div>
            </div>
          </div>
        </aside>
      </div>
    </div>
  )
}

/*
|--------------------------------------------------------------------------
| MESSAGE BUBBLE
|--------------------------------------------------------------------------
*/

function MessageBubble({
  message,
  isInterviewer,
  candidateName,
  metaTopic,
}: {
  message: ChatMessage
  isInterviewer: boolean
  candidateName: string
  metaTopic?: string
}) {
  return (
    <div
      className={`flex items-start gap-3 ${
        isInterviewer ? 'justify-start' : 'justify-end'
      }`}
    >
      {isInterviewer && (
        <Avatar type="interviewer" />
      )}

      <div
        className={`max-w-[88%] sm:max-w-[78%] ${
          isInterviewer ? '' : 'order-first'
        }`}
      >
        <div
          className={
            isInterviewer
              ? 'rounded-2xl rounded-tl-sm border border-white/[0.07] bg-[#08131d] px-4 py-4'
              : 'rounded-2xl rounded-tr-sm border border-cyan-400/10 bg-cyan-400/[0.07] px-4 py-4'
          }
        >
          {/* MESSAGE HEADER */}

          <div className="mb-2 flex flex-wrap items-center gap-2">
            <span
              className={`font-mono text-[8px] font-bold uppercase tracking-[0.22em] ${
                isInterviewer
                  ? 'text-cyan-400/70'
                  : 'text-white/40'
              }`}
            >
              {isInterviewer ? 'Interviewer' : candidateName}
            </span>

            {message.meta?.questionNumber != null && (
              <span className="rounded-full border border-white/10 bg-white/[0.03] px-2 py-0.5 font-mono text-[8px] text-white/35">
                Q {message.meta.questionNumber}
              </span>
            )}

            {metaTopic && (
              <span className="rounded-full border border-cyan-400/10 bg-cyan-400/[0.03] px-2 py-0.5 text-[8px] text-cyan-300/45">
                {metaTopic}
              </span>
            )}
          </div>

          {/* MESSAGE */}

          <p
            className={`whitespace-pre-wrap text-sm leading-7 ${
              isInterviewer
                ? 'text-white/80'
                : 'text-white/90'
            }`}
          >
            {message.content}
          </p>

          {/* STREAMING */}

          {message.streaming && (
            <div className="mt-3 flex items-center gap-2">
              <TypingDots />

              <span className="font-mono text-[9px] uppercase tracking-wider text-white/30">
                Generating response…
              </span>
            </div>
          )}
        </div>
      </div>

      {!isInterviewer && (
        <Avatar type="candidate" name={candidateName} />
      )}
    </div>
  )
}

/*
|--------------------------------------------------------------------------
| AVATAR
|--------------------------------------------------------------------------
*/

function Avatar({
  type,
  name,
}: {
  type: 'interviewer' | 'candidate'
  name?: string
}) {
  if (type === 'interviewer') {
    return (
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-cyan-400/20 bg-cyan-400/10 text-xs text-cyan-300">
        AI
      </div>
    )
  }

  return (
    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-white/10 bg-white/[0.06] text-[10px] font-semibold text-white/60">
      {getInitials(name ?? 'You')}
    </div>
  )
}

/*
|--------------------------------------------------------------------------
| EMPTY CONVERSATION
|--------------------------------------------------------------------------
*/

function EmptyConversation({
  candidateName,
}: {
  candidateName: string
}) {
  return (
    <div className="flex min-h-[380px] items-center justify-center">
      <div className="max-w-md text-center">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl border border-cyan-400/20 bg-cyan-400/[0.05] text-xl text-cyan-300">
          ◇
        </div>

        <p className="mt-5 font-mono text-[9px] font-bold uppercase tracking-[0.25em] text-cyan-400/60">
          Interview Ready
        </p>

        <h2 className="mt-2 text-lg font-semibold text-white">
          Welcome, {candidateName}
        </h2>

        <p className="mt-3 text-sm leading-6 text-white/35">
          Your interviewer will ask questions grounded in your
          cohort journey. Explain your decisions, trade-offs and
          technical reasoning in your own words.
        </p>
      </div>
    </div>
  )
}

/*
|--------------------------------------------------------------------------
| INSIGHT ROW
|--------------------------------------------------------------------------
*/

function InsightRow({
  label,
  value,
  highlight = false,
}: {
  label: string
  value: string
  highlight?: boolean
}) {
  return (
    <div>
      <p className="font-mono text-[8px] uppercase tracking-[0.2em] text-white/25">
        {label}
      </p>

      <p
        className={`mt-1 text-[11px] leading-5 ${
          highlight
            ? 'font-semibold text-white/85'
            : 'text-white/55'
        }`}
      >
        {value}
      </p>
    </div>
  )
}

/*
|--------------------------------------------------------------------------
| COVERAGE ITEM
|--------------------------------------------------------------------------
*/

function CoverageItem({
  label,
  value,
  progress,
}: {
  label: string
  value: string
  progress: number
}) {
  return (
    <div>
      <div className="mb-2 flex items-center justify-between">
        <span className="text-[10px] text-white/40">
          {label}
        </span>

        <span className="font-mono text-[9px] text-white/50">
          {value}
        </span>
      </div>

      <ProgressBar value={progress} />
    </div>
  )
}

/*
|--------------------------------------------------------------------------
| PROGRESS BAR
|--------------------------------------------------------------------------
*/

function ProgressBar({
  value,
}: {
  value: number
}) {
  return (
    <div className="h-1 overflow-hidden rounded-full bg-white/[0.06]">
      <div
        className="h-full rounded-full bg-cyan-400 shadow-[0_0_10px_rgba(34,211,238,.35)] transition-all duration-500"
        style={{
          width: `${Math.max(0, Math.min(value, 100))}%`,
        }}
      />
    </div>
  )
}

/*
|--------------------------------------------------------------------------
| TYPING DOTS
|--------------------------------------------------------------------------
*/

function TypingDots() {
  return (
    <div className="flex items-center gap-1">
      <span className="typing-dot h-1.5 w-1.5 rounded-full bg-cyan-400" />
      <span className="typing-dot h-1.5 w-1.5 rounded-full bg-cyan-400" />
      <span className="typing-dot h-1.5 w-1.5 rounded-full bg-cyan-400" />
    </div>
  )
}

/*
|--------------------------------------------------------------------------
| HELPERS
|--------------------------------------------------------------------------
*/

function getInitials(name: string) {
  const parts = name
    .trim()
    .split(/\s+/)
    .filter(Boolean)

  if (parts.length === 0) return 'YO'

  if (parts.length === 1) {
    return parts[0].slice(0, 2).toUpperCase()
  }

  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
}