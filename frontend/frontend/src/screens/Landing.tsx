import type { Candidate } from '../types/interview'

interface LandingProps {
  candidates: Candidate[]
  selectedId: string | null
  onSelect: (id: string) => void
  onStart: () => void
  starting: boolean
  loading?: boolean
  loadError?: string | null
  onRetryLoad?: () => void
}

function initials(name: string) {
  return name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0])
    .join('')
    .toUpperCase()
}

export function Landing({
  candidates,
  selectedId,
  onSelect,
  onStart,
  starting,
  loading = false,
  loadError = null,
  onRetryLoad,
}: LandingProps) {
  const selected = candidates.find(
    (candidate) => candidate.member.id === selectedId,
  )

  const canStart =
    Boolean(selected) &&
    !starting &&
    !loading &&
    !loadError

  return (
    <main className="min-h-svh bg-[#02070c] text-white">
      {/* =====================================================
          BACKGROUND
          ===================================================== */}

      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute left-[15%] top-[5%] h-[500px] w-[500px] rounded-full bg-cyan-500/[0.025] blur-[120px]" />

        <div className="absolute right-[5%] top-[20%] h-[450px] w-[450px] rounded-full bg-blue-500/[0.025] blur-[120px]" />

        <div
          className="absolute inset-0 opacity-[0.035]"
          style={{
            backgroundImage:
              'linear-gradient(rgba(255,255,255,.5) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,.5) 1px, transparent 1px)',
            backgroundSize: '60px 60px',
          }}
        />
      </div>

      {/* =====================================================
          TOP NAVBAR
          ===================================================== */}

      <header className="relative z-20 border-b border-white/[0.06] bg-[#02070c]/90 backdrop-blur-xl">
        <div className="mx-auto flex h-[72px] max-w-[1500px] items-center justify-between px-5 sm:px-8">
          {/* LOGO */}

          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2">
              <span className="text-2xl font-semibold tracking-[-0.05em]">
                ◇Viva
              </span>

              <span className="h-1.5 w-1.5 rounded-full bg-cyan-400 shadow-[0_0_12px_rgba(34,211,238,.8)]" />
            </div>

            <span className="hidden font-mono text-[9px] font-bold uppercase tracking-[0.25em] text-cyan-400/70 sm:block">
              AI Cohort Interview Desk
            </span>
          </div>

          {/* RIGHT NAV */}

          <div className="flex items-center gap-3">
            <button
              type="button"
              className="rounded-lg border border-white/10 bg-white/[0.025] px-4 py-2 text-[10px] font-semibold text-white/60 transition hover:border-white/20 hover:bg-white/[0.05] hover:text-white"
            >
              About Viva
            </button>

            <button
              type="button"
              aria-label="Appearance"
              className="flex h-9 w-9 items-center justify-center rounded-lg border border-white/10 bg-white/[0.025] text-white/45 transition hover:bg-white/[0.05] hover:text-white"
            >
              ☼
            </button>
          </div>
        </div>
      </header>

      {/* =====================================================
          MAIN CONTENT
          ===================================================== */}

      <div className="relative z-10 mx-auto max-w-[1500px] px-4 py-4 sm:px-6 lg:px-8">
        <div className="grid overflow-hidden rounded-2xl border border-white/[0.08] bg-[#040b11]/95 shadow-[0_30px_100px_-40px_rgba(0,0,0,.9)] lg:grid-cols-[280px_minmax(0,1fr)_310px]">

          {/* =================================================
              LEFT — HERO
              ================================================= */}

          <section className="border-b border-white/[0.06] p-6 sm:p-8 lg:border-b-0 lg:border-r">
            {/* SECTION NUMBER */}

            <div className="flex items-center gap-3">
              <span className="flex h-7 w-7 items-center justify-center rounded-md border border-cyan-400/20 bg-cyan-400/[0.05] font-mono text-[9px] font-bold text-cyan-400">
                01
              </span>

              <span className="font-mono text-[9px] font-bold uppercase tracking-[0.25em] text-white/35">
                Welcome
              </span>
            </div>

            {/* HERO */}

            <div className="mt-12">
              <p className="font-mono text-[9px] font-bold uppercase tracking-[0.25em] text-cyan-400">
                Adaptive technical interview
              </p>

              <h1 className="mt-5 text-[clamp(2.5rem,4vw,4.2rem)] font-semibold leading-[0.95] tracking-[-0.055em] text-white">
                Practice the
                <br />
                interview on what
                <br />
                you{' '}
                <span className="text-cyan-400">
                  actually built.
                </span>
              </h1>

              <p className="mt-7 max-w-sm text-sm leading-6 text-white/40">
                An adaptive technical interview across your
                31-day journey. Follow-ups, coverage rules,
                and feedback you can act on.
              </p>
            </div>

            {/* FEATURES */}

            <div className="mt-10 space-y-4">
              <Feature
                icon="◈"
                text="Personalized to your cohort progress"
              />

              <Feature
                icon="◉"
                text="Follow-up based conversations"
              />

              <Feature
                icon="◇"
                text="Curriculum grounded questions"
              />

              <Feature
                icon="↗"
                text="Actionable feedback"
              />
            </div>

            {/* BOTTOM */}

            <div className="mt-12 border-t border-white/[0.06] pt-6 lg:mt-20">
              <p className="font-mono text-[9px] font-bold uppercase tracking-[0.2em] text-cyan-400/60">
                31 DAYS · RAG · AGENTS · MCP · PRODUCTION
              </p>
            </div>
          </section>

          {/* =================================================
              CENTER — CANDIDATE SELECTOR
              ================================================= */}

          <section className="min-w-0 border-b border-white/[0.06] p-5 sm:p-7 lg:border-b-0 lg:border-r">
            {/* HEADER */}

            <div className="mb-6 flex items-end justify-between">
              <div>
                <div className="flex items-center gap-3">
                  <span className="flex h-7 w-7 items-center justify-center rounded-md border border-cyan-400/20 bg-cyan-400/[0.05] font-mono text-[9px] font-bold text-cyan-400">
                    02
                  </span>

                  <p className="font-mono text-[9px] font-bold uppercase tracking-[0.25em] text-cyan-400">
                    Choose a profile
                  </p>
                </div>

                <p className="mt-3 text-xs text-white/35">
                  Progress shapes the questions.
                </p>
              </div>

              <div className="text-right">
                <p className="text-2xl font-semibold tracking-tight text-white/70">
                  {candidates.length}
                </p>

                <p className="font-mono text-[8px] uppercase tracking-[0.2em] text-white/25">
                  Candidates
                </p>
              </div>
            </div>

            {/* ERROR */}

            {loadError && (
              <div className="rounded-xl border border-red-400/20 bg-red-400/[0.04] p-5">
                <div className="flex items-start gap-3">
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-red-400/10 text-red-300">
                    !
                  </div>

                  <div>
                    <h3 className="text-sm font-semibold text-white">
                      Profiles unavailable
                    </h3>

                    <p className="mt-2 text-xs leading-5 text-white/40">
                      {loadError}
                    </p>

                    {onRetryLoad && (
                      <button
                        type="button"
                        onClick={onRetryLoad}
                        className="mt-4 rounded-lg bg-white/10 px-4 py-2 text-[10px] font-bold uppercase tracking-wider text-white transition hover:bg-white/15"
                      >
                        Retry
                      </button>
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* LOADING */}

            {!loadError && loading && (
              <div className="space-y-2">
                {Array.from({ length: 6 }).map((_, index) => (
                  <div
                    key={index}
                    className="h-[78px] animate-pulse rounded-xl border border-white/[0.04] bg-white/[0.025]"
                  />
                ))}
              </div>
            )}

            {/* CANDIDATES */}

            {!loadError && !loading && (
              <div className="max-h-[620px] space-y-2 overflow-y-auto pr-1">
                {candidates.length === 0 ? (
                  <div className="rounded-xl border border-dashed border-white/10 px-5 py-12 text-center">
                    <p className="text-sm font-medium text-white/50">
                      No candidates available
                    </p>

                    <p className="mt-2 text-xs text-white/25">
                      Candidate profiles will appear here.
                    </p>
                  </div>
                ) : (
                  candidates.map((candidate) => {
                    const active =
                      candidate.member.id === selectedId

                    const skipped =
                      candidate.missions.filter(
                        (mission) => mission.skipped,
                      ).length

                    const completed =
                      candidate.signals.missionsCompleted

                    return (
                      <button
                        key={candidate.member.id}
                        type="button"
                        onClick={() =>
                          onSelect(candidate.member.id)
                        }
                        className={`group flex w-full items-center gap-4 rounded-xl border p-4 text-left transition-all duration-200 ${
                          active
                            ? 'border-cyan-400/60 bg-cyan-400/[0.07] shadow-[0_0_30px_rgba(34,211,238,.06)]'
                            : 'border-white/[0.045] bg-white/[0.02] hover:border-white/[0.12] hover:bg-white/[0.045]'
                        }`}
                      >
                        {/* AVATAR */}

                        <div
                          className={`relative flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                            active
                              ? 'border border-cyan-300/40 bg-cyan-400 text-[#021016]'
                              : 'border border-white/10 bg-white/[0.06] text-white/60'
                          }`}
                        >
                          {initials(candidate.member.name)}

                          {active && (
                            <span className="absolute -bottom-0.5 -right-0.5 h-3 w-3 rounded-full border-2 border-[#071018] bg-emerald-400" />
                          )}
                        </div>

                        {/* INFO */}

                        <div className="min-w-0 flex-1">
                          <p
                            className={`truncate text-sm font-semibold ${
                              active
                                ? 'text-white'
                                : 'text-white/80'
                            }`}
                          >
                            {candidate.member.name}
                          </p>

                          <p
                            className={`mt-1 truncate text-[10px] ${
                              active
                                ? 'text-white/45'
                                : 'text-white/30'
                            }`}
                          >
                            {candidate.member.jobRole}

                            {candidate.member.yearsExperience >
                              0 &&
                              ` · ${candidate.member.yearsExperience}y`}
                          </p>

                          <div className="mt-2 flex items-center gap-2">
                            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />

                            <span
                              className={`text-[9px] ${
                                active
                                  ? 'text-emerald-300/80'
                                  : 'text-white/30'
                              }`}
                            >
                              {completed} Completed
                            </span>

                            {skipped > 0 && (
                              <>
                                <span className="text-white/15">
                                  ·
                                </span>

                                <span className="text-[9px] text-orange-300/60">
                                  {skipped} Skipped
                                </span>
                              </>
                            )}
                          </div>
                        </div>

                        {/* ARROW */}

                        <div
                          className={`hidden h-8 w-8 shrink-0 items-center justify-center rounded-full sm:flex ${
                            active
                              ? 'text-cyan-300'
                              : 'text-white/20 group-hover:text-white/50'
                          }`}
                        >
                          →
                        </div>
                      </button>
                    )
                  })
                )}
              </div>
            )}
          </section>

          {/* =================================================
              RIGHT — INTERVIEW CONFIG
              ================================================= */}

          <section className="flex flex-col bg-[#050c13] p-5 sm:p-7">
            {/* SECTION HEADER */}

            <div className="flex items-center gap-3">
              <span className="flex h-7 w-7 items-center justify-center rounded-md border border-cyan-400/20 bg-cyan-400/[0.05] font-mono text-[9px] font-bold text-cyan-400">
                03
              </span>

              <p className="font-mono text-[9px] font-bold uppercase tracking-[0.25em] text-cyan-400">
                What it covers
              </p>
            </div>

            {/* COVERAGE LIST */}

            <div className="mt-7 space-y-5">
              <ConfigFeature
                icon="◉"
                title="We analyze your 31-day journey"
              />

              <ConfigFeature
                icon="▣"
                title="Pick the right topics to focus"
              />

              <ConfigFeature
                icon="◌"
                title="Ask follow-ups, not a quiz"
              />

              <ConfigFeature
                icon="♢"
                title="Give feedback you can act on"
              />
            </div>

            {/* INTERVIEW CONFIG */}

            <div className="mt-8 rounded-xl border border-white/[0.07] bg-[#071018] p-4">
              <p className="font-mono text-[9px] font-bold uppercase tracking-[0.22em] text-cyan-400/60">
                Interview Config
              </p>

              <div className="mt-5 space-y-4">
                <ConfigRow
                  label="Minimum Questions"
                  value="8+"
                />

                <ConfigRow
                  label="Minimum Curriculum Days"
                  value="4+"
                />

                <ConfigRow
                  label="Interview Mode"
                  value="Technical Deep Dive"
                />

                <div className="flex items-start justify-between gap-4">
                  <span className="text-[10px] text-white/35">
                    Focus Areas
                  </span>

                  <div className="flex max-w-[155px] flex-wrap justify-end gap-1.5">
                    {[
                      'Architecture',
                      'Decisions',
                      'Tradeoffs',
                      'Debugging',
                    ].map((area) => (
                      <span
                        key={area}
                        className="rounded-full border border-cyan-400/10 bg-cyan-400/[0.04] px-2 py-1 text-[8px] text-cyan-300/55"
                      >
                        {area}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            </div>

            {/* SELECTED CANDIDATE */}

            <div className="mt-5 rounded-xl border border-white/[0.07] bg-white/[0.02] p-4">
              <p className="font-mono text-[8px] font-bold uppercase tracking-[0.2em] text-white/25">
                Selected Candidate
              </p>

              {selected ? (
                <div className="mt-3 flex items-center gap-3">
                  <div className="flex h-9 w-9 items-center justify-center rounded-full bg-cyan-400 text-[10px] font-bold text-[#021016]">
                    {initials(selected.member.name)}
                  </div>

                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-white/80">
                      {selected.member.name}
                    </p>

                    <p className="truncate text-[9px] text-white/30">
                      {selected.member.jobRole}
                    </p>
                  </div>
                </div>
              ) : (
                <p className="mt-3 text-xs text-white/25">
                  Select a candidate to continue.
                </p>
              )}
            </div>

            {/* START */}

            <div className="mt-auto pt-6">
              <button
                type="button"
                disabled={!canStart}
                onClick={onStart}
                className="group flex w-full items-center justify-center gap-3 rounded-xl bg-cyan-400 px-5 py-4 text-sm font-bold text-[#021016] shadow-[0_10px_40px_-15px_rgba(34,211,238,.7)] transition-all duration-200 hover:bg-cyan-300 hover:shadow-[0_15px_50px_-15px_rgba(34,211,238,.8)] disabled:cursor-not-allowed disabled:opacity-30"
              >
                {starting
                  ? 'Opening interview...'
                  : 'Start Interview'}

                {!starting && (
                  <span className="text-lg transition-transform duration-200 group-hover:translate-x-1">
                    →
                  </span>
                )}
              </button>

              <div className="mt-3 flex items-center justify-center gap-2">
                <span className="text-[10px] text-white/20">
                  ♙
                </span>

                <span className="text-[9px] text-white/25">
                  Your data is private and secure
                </span>
              </div>
            </div>
          </section>
        </div>

        {/* =====================================================
            MOBILE STATS
            ===================================================== */}

        <div className="mt-4 grid grid-cols-3 gap-2 lg:hidden">
          <StatCard
            value="31"
            label="Interview Days"
          />

          <StatCard
            value="AI"
            label="Adaptive"
          />

          <StatCard
            value="∞"
            label="Follow-ups"
          />
        </div>

        {/* FOOTER */}

        <div className="flex flex-col items-center justify-between gap-3 px-2 py-5 sm:flex-row">
          <p className="font-mono text-[8px] uppercase tracking-[0.2em] text-white/15">
            VIVA · AI COHORT INTERVIEW DESK
          </p>

          <p className="text-[9px] text-white/15">
            Built for adaptive technical interviews
          </p>
        </div>
      </div>
    </main>
  )
}

/*
|--------------------------------------------------------------------------
| FEATURE
|--------------------------------------------------------------------------
*/

function Feature({
  icon,
  text,
}: {
  icon: string
  text: string
}) {
  return (
    <div className="flex items-center gap-3">
      <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-cyan-400/10 bg-cyan-400/[0.04] text-[10px] text-cyan-400/70">
        {icon}
      </span>

      <span className="text-[10px] text-white/40">
        {text}
      </span>
    </div>
  )
}

/*
|--------------------------------------------------------------------------
| RIGHT SIDE FEATURE
|--------------------------------------------------------------------------
*/

function ConfigFeature({
  icon,
  title,
}: {
  icon: string
  title: string
}) {
  return (
    <div className="flex items-center gap-3">
      <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-cyan-400/10 bg-cyan-400/[0.04] text-[10px] text-cyan-400">
        {icon}
      </span>

      <span className="text-[10px] font-medium text-white/60">
        {title}
      </span>
    </div>
  )
}

/*
|--------------------------------------------------------------------------
| CONFIG ROW
|--------------------------------------------------------------------------
*/

function ConfigRow({
  label,
  value,
}: {
  label: string
  value: string
}) {
  return (
    <div className="flex items-center justify-between gap-4">
      <span className="text-[10px] text-white/30">
        {label}
      </span>

      <span className="text-right text-[10px] font-medium text-white/70">
        {value}
      </span>
    </div>
  )
}

/*
|--------------------------------------------------------------------------
| STAT CARD
|--------------------------------------------------------------------------
*/

function StatCard({
  value,
  label,
}: {
  value: string
  label: string
}) {
  return (
    <div className="rounded-xl border border-white/[0.07] bg-[#071018] p-4">
      <p className="text-lg font-semibold text-white">
        {value}
      </p>

      <p className="mt-1 font-mono text-[8px] uppercase tracking-wider text-white/25">
        {label}
      </p>
    </div>
  )
}