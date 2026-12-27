import { TrackJob } from './Applications'
import { useEffect, useRef, useState } from 'react'
import { ArrowUpRight, CheckCircle2, CircleAlert, Loader2, Workflow } from 'lucide-react'

type Job = {
  title: string
  company: string
  location: string
  url: string
  sponsorship?: string
  evidence?: string
  matched_skills?: string[]
  skill_gap?: {
    matched_required: string[]
    missing_required: string[]
    missing_preferred: string[]
  }
  cover_letter?: string
}
type Step = { step: string; detail?: string; seconds?: number }
type Update =
  | ({ kind: 'start' | 'done' } & Step)
  | { kind: 'result'; jobs: Job[]; message?: string }
  | { kind: 'error'; message: string }

const labels: Record<string, string> = {
  plan: 'Search plan',
  load_profile: 'Candidate profile',
  search_jobs: 'Vacancy search',
  verify_sponsorship: 'Sponsorship review',
  rank_jobs: 'CV comparison',
  shortlist_jobs: 'Shortlist',
  analyse_skill_gaps: 'Skills review',
  generate_cover_letter: 'Cover letter draft',
}

async function run(question: string, signal: AbortSignal, receive: (event: Update) => void) {
  const response = await fetch('/api/agent/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
    signal,
  })
  if (
    !response.ok ||
    !response.body ||
    !response.headers.get('content-type')?.includes('text/event-stream')
  )
    throw new Error('Cannot start the agent. Check FastAPI and the Vite proxy.')
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  let finished = false
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += value
      const frames = buffer.split(/\r?\n\r?\n/)
      buffer = frames.pop() ?? ''
      for (const frame of frames) {
        if (!frame.startsWith('data:')) continue
        const event: Update = JSON.parse(frame.slice(5))
        receive(event)
        if (event.kind === 'result' || event.kind === 'error') finished = true
      }
    }
    if (!finished) throw new Error('Connection closed before the run finished.')
  } finally {
    reader.releaseLock()
  }
}

export default function AgentRun({
  question,
  disabled,
}: {
  question: string
  disabled: boolean
}) {
  const [steps, setSteps] = useState<Step[]>([])
  const [jobs, setJobs] = useState<Job[]>([])
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [last, setLast] = useState('')
  const controller = useRef<AbortController | null>(null)
  useEffect(() => () => controller.current?.abort(), [])
  async function start() {
    if (busy || !question.trim()) return
    const token = new AbortController()
    controller.current = token
    setBusy(true)
    setError('')
    setJobs([])
    setSteps([])
    setMessage('')
    setLast(question.trim())
    try {
      await run(question.trim(), token.signal, (e) => {
        if (e.kind === 'start') setSteps((old) => [...old, e])
        if (e.kind === 'done') setSteps((old) => old.map((s) => (s.step === e.step ? e : s)))
        if (e.kind === 'error') setError(e.message)
        if (e.kind === 'result') {
          setJobs(e.jobs)
          setMessage(e.message ?? '')
        }
      })
    } catch (err) {
      setError(
        token.signal.aborted
          ? 'Stopped watching this run.'
          : err instanceof Error
            ? err.message
            : 'Connection lost.',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mt-4 border-t border-white/10 pt-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="text-xs text-zinc-400">
          For a multi-step job search, type above and select Run agent.
        </span>
        {busy ? (
          <button
            onClick={() => controller.current?.abort()}
            className="rounded-lg border border-white/15 px-4 py-2 text-sm"
          >
            Stop watching
          </button>
        ) : (
          <button
            onClick={start}
            disabled={disabled || !question.trim() || question.length > 2000}
            className="flex items-center gap-2 rounded-lg bg-violet-600 px-4 py-2 text-sm font-medium text-white hover:bg-violet-500 disabled:opacity-50"
          >
            <Workflow size={16} /> Run agent
          </button>
        )}
      </div>
      {last && (
        <div className="mt-5 rounded-xl bg-black/20 p-4 text-sm">
          <h3 className="font-semibold">Run activity</h3>
          <p className="mb-4 mt-1 break-words text-zinc-400">{last}</p>
          <ol aria-live="polite" className="space-y-3">
            {steps.map((s) => (
              <li key={s.step} className="flex items-center gap-3">
                {s.seconds !== undefined ? (
                  <CheckCircle2 size={16} className="text-emerald-400" />
                ) : error ? (
                  <CircleAlert size={16} className="text-amber-400" />
                ) : (
                  <Loader2 size={16} className="animate-spin text-violet-400" />
                )}
                <span className="flex-1">
                  {labels[s.step] ?? s.step}{' '}
                  <span className="text-xs text-zinc-400">{s.detail}</span>
                </span>
                <span className="text-xs tabular-nums text-zinc-400">
                  {s.seconds !== undefined
                    ? s.seconds.toFixed(2) + 's'
                    : error
                      ? 'Stopped'
                      : 'Running'}
                </span>
              </li>
            ))}
          </ol>
          {error && (
            <p role="alert" className="mt-4 text-rose-300">
              {error}
            </p>
          )}
          {message && <p className="mt-4 text-amber-300">{message}</p>}
          {jobs.length > 0 && (
            <p className="mt-5 text-xs text-zinc-400">
              Search results · Up to 15 vacancies considered for ranking or sponsorship checks.
              Verify details with the employer.
            </p>
          )}
          {jobs.map((job, i) => (
            <article
              key={job.url + i}
              className="mt-4 space-y-2 border-t border-white/10 pt-4"
            >
              <h4 className="font-semibold text-violet-300">
                {i + 1}. {job.title}
              </h4>
              <p className="text-zinc-400">
                {job.company} · {job.location}
              </p>
              {job.url.startsWith('https://') && (
                <a
                  href={job.url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-violet-300 hover:underline"
                >
                  View vacancy <ArrowUpRight size={14} />
                </a>
              )}
              {job.sponsorship && <p>Sponsorship · {job.sponsorship}</p>}
              {job.evidence && (
                <blockquote className="border-l border-violet-400 pl-3 text-zinc-400">
                  {job.evidence}
                </blockquote>
              )}
              {!!job.matched_skills?.length && (
                <p>Skills mentioned · {job.matched_skills.join(', ')}</p>
              )}
              {job.skill_gap && (
                <div className="space-y-2 text-zinc-300">
                  <p>
                    Matched requirements ·{' '}
                    {job.skill_gap.matched_required.join(', ') || 'None detected'}
                  </p>
                  <p>
                    Required skills missing from profile ·{' '}
                    {job.skill_gap.missing_required.join(', ') || 'None detected'}
                  </p>
                  <p>
                    Preferred skills missing from profile ·{' '}
                    {job.skill_gap.missing_preferred.join(', ') || 'None detected'}
                  </p>
                </div>
              )}
              {job.cover_letter && (
                <details className="rounded-lg border border-white/10 p-3">
                  <summary className="cursor-pointer text-violet-300">
                    Review cover letter draft
                  </summary>
                  <p className="my-3 text-xs text-amber-300">
                    Check claims and placeholders before use. Nothing has been sent.
                  </p>
                  <p className="whitespace-pre-wrap leading-6">{job.cover_letter}</p>
                </details>
              )}
            <TrackJob job={job} />
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
