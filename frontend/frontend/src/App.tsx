import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from 'react'

import {
  fetchCandidates,
  friendlyApiMessage,
  postInterview,
} from './api/client'

import { enrichFeedbackFromTranscript } from './lib/exportReport.ts'
import {
  pickThinkingPhrase,
  streamText,
} from './lib/streamText'

import { InterviewScreen } from './screens/InterviewScreen'
import { Landing } from './screens/Landing'
import { Report } from './screens/Report'

import type {
  AppScreen,
  Candidate,
  ChatMessage,
  Feedback,
  InterviewMeta,
  InterviewResponse,
  ThinkingKind,
} from './types/interview'

/* =========================================================
   HELPERS
========================================================= */

function newId() {
  return crypto.randomUUID()
}

/* =========================================================
   APP
========================================================= */

export default function App() {
  // -------------------------------------------------------
  // Candidate state
  // -------------------------------------------------------

  const [candidates, setCandidates] = useState<
    Candidate[]
  >([])

  const [candidatesLoading, setCandidatesLoading] =
    useState(true)

  const [candidatesError, setCandidatesError] =
    useState<string | null>(null)

  const [selectedId, setSelectedId] = useState<
    string | null
  >(null)

  // -------------------------------------------------------
  // Interview state
  // -------------------------------------------------------

  const [screen, setScreen] =
    useState<AppScreen>('landing')

  const [sessionId, setSessionId] = useState<
    string | null
  >(null)

  const [messages, setMessages] = useState<
    ChatMessage[]
  >([])

  const [waiting, setWaiting] = useState(false)

  const [streaming, setStreaming] = useState(false)

  const [thinkingPhrase, setThinkingPhrase] =
    useState<string | null>(null)

  const [starting, setStarting] = useState(false)

  const [progress, setProgress] =
    useState<InterviewMeta | null>(null)

  const [feedback, setFeedback] =
    useState<Feedback | null>(null)

  const [error, setError] =
    useState<string | null>(null)

  // -------------------------------------------------------
  // Streaming controller
  // -------------------------------------------------------

  const streamAbort =
    useRef<AbortController | null>(null)

  // -------------------------------------------------------
  // Selected candidate
  // -------------------------------------------------------

  const selected =
    candidates.find(
      (candidate) =>
        candidate.member.id === selectedId,
    ) ?? null

  // =======================================================
  // LOAD CANDIDATES
  // =======================================================

  const loadCandidates = useCallback(async () => {
    setCandidatesLoading(true)
    setCandidatesError(null)

    try {
      const list = await fetchCandidates()

      setCandidates(list)

      setSelectedId((previous) => {
        if (
          previous &&
          list.some(
            (candidate) =>
              candidate.member.id === previous,
          )
        ) {
          return previous
        }

        return list[0]?.member.id ?? null
      })
    } catch (err) {
      setCandidates([])
      setSelectedId(null)

      setCandidatesError(
        friendlyApiMessage(err),
      )
    } finally {
      setCandidatesLoading(false)
    }
  }, [])

  // Load candidates when application starts.

  useEffect(() => {
    void loadCandidates()
  }, [loadCandidates])

  // =======================================================
  // THINKING STATE
  // =======================================================

  function beginThinking(kind: ThinkingKind) {
    setThinkingPhrase((previous) =>
      pickThinkingPhrase(
        kind,
        previous ?? undefined,
      ),
    )

    setWaiting(true)
  }

  // =======================================================
  // PLAY INTERVIEWER RESPONSE
  // =======================================================

  async function playInterviewerReply(
    response: InterviewResponse,
  ) {
    // -----------------------------------------------------
    // Update progress
    // -----------------------------------------------------

    if (response.meta) {
      setProgress((previous) => ({
        ...previous,
        ...response.meta,
      }))
    }

    // -----------------------------------------------------
    // Create message
    // -----------------------------------------------------

    const messageId = newId()

    setWaiting(false)
    setThinkingPhrase(null)
    setStreaming(true)

    // Add empty interviewer message.
    // streamText progressively fills it.

    setMessages((previous) => [
      ...previous,
      {
        id: messageId,
        role: 'interviewer',
        content: '',
        meta: response.meta,
        streaming: true,
      },
    ])

    // -----------------------------------------------------
    // Cancel previous stream
    // -----------------------------------------------------

    streamAbort.current?.abort()

    const controller =
      new AbortController()

    streamAbort.current = controller

    try {
      await streamText(
        response.reply,

        (partial) => {
          setMessages((previous) =>
            previous.map((message) =>
              message.id === messageId
                ? {
                    ...message,
                    content: partial,
                  }
                : message,
            ),
          )
        },

        {
          signal: controller.signal,
        },
      )
    } catch (err) {
      if (
        err instanceof DOMException &&
        err.name === 'AbortError'
      ) {
        return
      }

      throw err
    }

    // -----------------------------------------------------
    // Finish streaming
    // -----------------------------------------------------

    setMessages((previous) => {
      const next = previous.map(
        (message) =>
          message.id === messageId
            ? {
                ...message,
                streaming: false,
              }
            : message,
      )

      // -----------------------------------------------
      // Generate final feedback
      // -----------------------------------------------

      if (
        response.done &&
        response.feedback
      ) {
        const enriched =
          enrichFeedbackFromTranscript(
            response.feedback,
            next,
          )

        queueMicrotask(() => {
          setFeedback(enriched)
        })
      }

      return next
    })

    setStreaming(false)

    // -----------------------------------------------------
    // Move to report
    // -----------------------------------------------------

    if (
      response.done &&
      response.feedback
    ) {
      await new Promise((resolve) =>
        setTimeout(resolve, 450),
      )

      setScreen('report')
    }
  }

  // =======================================================
  // START INTERVIEW
  // =======================================================

  async function startInterview() {
    if (!selected) {
      return
    }

    setStarting(true)
    setError(null)

    const session = newId()

    setSessionId(session)
    setMessages([])
    setFeedback(null)
    setProgress(null)

    try {
      // Switch UI immediately.

      setScreen('interview')

      // Show thinking state.

      beginThinking('start')

      // Start backend interview.

      const response =
        await postInterview({
          sessionId: session,
          candidate: selected,
        })

      // Stream interviewer response.

      await playInterviewerReply(
        response,
      )
    } catch (err) {
      setError(
        friendlyApiMessage(err),
      )

      setScreen('landing')

      setWaiting(false)
      setStreaming(false)
      setThinkingPhrase(null)
    } finally {
      setStarting(false)
    }
  }

  // =======================================================
  // SEND CANDIDATE ANSWER
  // =======================================================

  async function sendMessage(
    text: string,
  ) {
    const cleanText = text.trim()

    if (
      !sessionId ||
      waiting ||
      streaming ||
      !cleanText
    ) {
      return
    }

    setError(null)

    // -----------------------------------------------------
    // Add candidate answer immediately
    // -----------------------------------------------------

    setMessages((previous) => [
      ...previous,
      {
        id: newId(),
        role: 'candidate',
        content: cleanText,
      },
    ])

    // -----------------------------------------------------
    // Backend decides next follow-up
    // -----------------------------------------------------

    beginThinking('afterAnswer')

    try {
      const response =
        await postInterview({
          sessionId,
          message: cleanText,
        })

      await playInterviewerReply(
        response,
      )
    } catch (err) {
      setError(
        friendlyApiMessage(err),
      )

      setWaiting(false)
      setThinkingPhrase(null)
    }
  }

  // =======================================================
  // WRAP UP INTERVIEW
  // =======================================================

  async function wrapUpEarly() {
    if (
      !sessionId ||
      waiting ||
      streaming
    ) {
      return
    }

    setError(null)

    beginThinking('wrapUp')

    try {
      const response =
        await postInterview({
          sessionId,
          action: 'wrap_up',
        })

      await playInterviewerReply(
        response,
      )
    } catch (err) {
      setError(
        friendlyApiMessage(err),
      )

      setWaiting(false)
      setThinkingPhrase(null)
    }
  }

  // =======================================================
  // RESET
  // =======================================================

  function resetToLanding() {
    // Stop active stream.

    streamAbort.current?.abort()

    // Clear application state.

    setScreen('landing')

    setSessionId(null)

    setMessages([])

    setFeedback(null)

    setProgress(null)

    setWaiting(false)

    setStreaming(false)

    setThinkingPhrase(null)

    setError(null)
  }

  // =======================================================
  // RENDER
  // =======================================================

  return (
    <div className="min-h-screen bg-[#02070c]">
      {/* ===================================================
          GLOBAL ERROR BANNER
      =================================================== */}

      {error && (
        <div className="fixed left-1/2 top-4 z-[100] w-[min(92vw,720px)] -translate-x-1/2">
          <div className="rounded-xl border border-red-400/20 bg-[#0a1118]/95 p-4 shadow-2xl shadow-black/50 backdrop-blur-xl">
            <div className="flex items-start gap-3">
              {/* Icon */}

              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-red-400/10 text-sm font-bold text-red-300">
                !
              </div>

              {/* Content */}

              <div className="min-w-0 flex-1">
                <p className="text-xs font-semibold text-red-300">
                  Something went wrong
                </p>

                <p className="mt-1 text-xs leading-5 text-white/45">
                  {error}
                </p>

                {screen === 'interview' && (
                  <p className="mt-1 text-[10px] text-white/25">
                    Your answers are still here — retry
                    sending, or exit and restart.
                  </p>
                )}
              </div>

              {/* Close */}

              <button
                type="button"
                onClick={() =>
                  setError(null)
                }
                className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-white/25 transition hover:bg-white/[0.05] hover:text-white"
                aria-label="Dismiss error"
              >
                ×
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ===================================================
          LANDING
      =================================================== */}

      {screen === 'landing' && (
        <Landing
          candidates={candidates}
          selectedId={selectedId}
          onSelect={setSelectedId}
          onStart={startInterview}
          starting={starting}
          loading={candidatesLoading}
          loadError={candidatesError}
          onRetryLoad={loadCandidates}
        />
      )}

      {/* ===================================================
          INTERVIEW
      =================================================== */}

      {screen === 'interview' &&
        selected && (
          <InterviewScreen
            candidateName={
              selected.member.name
            }
            messages={messages}
            waiting={waiting}
            streaming={streaming}
            thinkingPhrase={
              thinkingPhrase
            }
            progress={progress}
            onSend={sendMessage}
            onWrapUp={wrapUpEarly}
            onAbort={resetToLanding}
          />
        )}

      {/* ===================================================
          REPORT
      =================================================== */}

      {screen === 'report' &&
        selected &&
        feedback && (
          <Report
            candidate={selected}
            feedback={feedback}
            transcript={messages}
            onRestart={resetToLanding}
          />
        )}
    </div>
  )
}