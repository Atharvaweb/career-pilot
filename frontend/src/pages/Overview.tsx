import { useState } from 'react'
import { sendMessage, type ChatMessage } from '../lib/api'
import ReactMarkdown from 'react-markdown'
import {
  ArrowUp,
  ArrowUpRight,
  BriefcaseBusiness,
  Bookmark,
  CalendarDays,
  CheckCircle2,
  MapPin,
  Sparkles,
} from 'lucide-react'

const jobs = [
  {
    id: 1,
    title: 'Applied AI Engineer',
    company: 'Northstar Labs',
    location: 'London · Hybrid',
    salary: '£50k – £65k',
    match: 94,
    sponsored: true,
    logo: 'N',
    colour: 'bg-violet-500/15 text-violet-300',
  },
  {
    id: 2,
    title: 'Junior Machine Learning Engineer',
    company: 'Forma Intelligence',
    location: 'Bristol · Hybrid',
    salary: '£40k – £48k',
    match: 89,
    sponsored: true,
    logo: 'F',
    colour: 'bg-blue-500/15 text-blue-300',
  },
  {
    id: 3,
    title: 'AI Automation Engineer',
    company: 'Orbit Systems',
    location: 'Manchester · Remote',
    salary: '£45k – £55k',
    match: 86,
    sponsored: false,
    logo: 'O',
    colour: 'bg-orange-500/15 text-orange-300',
  },
]

const suggestions = [
  'Find sponsored AI roles',
  'Review my CV',
  'Prepare for an interview',
]

export default function Overview() {
  const [prompt, setPrompt] = useState('')
  const [savedJobs, setSavedJobs] = useState<number[]>([])
  const [message, setMessage] = useState('')
  const [history, setHistory] = useState<ChatMessage[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState('')
  const stats = [
    {
      label: 'Job matches',
      value: jobs.length,
      icon: BriefcaseBusiness,
      colour: 'text-violet-400',
    },
    {
      label: 'Sponsorship offered',
      value: jobs.filter(job => job.sponsored).length,
      icon: CheckCircle2,
      colour: 'text-emerald-400',
    },
    {
      label: 'Saved jobs',
      value: savedJobs.length,
      icon: Bookmark,
      colour: 'text-blue-400',
    },
    {
      label: 'Interviews',
      value: 0,
      icon: CalendarDays,
      colour: 'text-amber-400',
    },
  ]

  function toggleSave(id: number) {
    setSavedJobs(current =>
      current.includes(id)
        ? current.filter(jobId => jobId !== id)
        : [...current, id]
    )
  }

async function handleSubmit() {
  const question = prompt.trim()

  if (!question || isLoading) return

  setIsLoading(true)
  setError('')
  setMessage('')

  try {
    const reply = await sendMessage(question, history)

    const exchange: ChatMessage[] = [
    { role: 'user', content: question },
    { role: 'assistant', content: reply },
    ]

    setHistory(previous => [...previous, ...exchange].slice(-4))
    setMessage(reply)
    setPrompt('')
  } catch (err) {
    setError(
      err instanceof Error
        ? err.message
        : 'Unable to reach CareerPilot.'
    )
  } finally {
    setIsLoading(false)
  }
}

  return (
    <div className="mx-auto max-w-6xl space-y-8">

      <header>
        <div className="flex items-center gap-3">
          <h1 className="text-3xl font-semibold tracking-tight">
            Welcome back, Atharva
          </h1>

          <span className="rounded-md border border-white/10 px-2 py-1 text-xs text-zinc-400">
            Demo
          </span>
        </div>

        <p className="mt-2 text-sm text-zinc-400">
          Here's what's happening with your job search.
        </p>
      </header>

      <section className="rounded-2xl border border-violet-400/20 bg-[#121419] p-5">

        <div className="mb-4 flex items-center gap-2">
          <Sparkles size={18} className="text-violet-400" />
          <span className="text-sm font-medium">
            Ask CareerPilot
          </span>
        </div>

        <textarea
          value={prompt}
          onChange={event => setPrompt(event.target.value)}
          placeholder="Find me AI engineering roles in the UK offering visa sponsorship..."
          aria-label="Ask CareerPilot"
          className="min-h-20 w-full resize-none bg-transparent text-sm
            text-zinc-200 outline-none placeholder:text-zinc-500"
        />

        <div className="flex items-center justify-between gap-3">

          <div className="flex flex-wrap gap-2">
            {suggestions.map(suggestion => (
              <button
                key={suggestion}
                onClick={() => setPrompt(suggestion)}
                className="cursor-pointer rounded-lg border border-white/10
                  px-3 py-2 text-xs text-zinc-400 transition-colors
                  hover:border-violet-400/40 hover:text-white"
              >
                {suggestion}
              </button>
            ))}
          </div>

          <button
            onClick={handleSubmit}
            disabled={!prompt.trim() || isLoading}
            aria-label="Send message"
            className="flex h-9 w-9 shrink-0 cursor-pointer items-center
              justify-center rounded-lg bg-violet-600 transition-colors
              hover:bg-violet-500 disabled:opacity-40"
          >
            <ArrowUp size={19} />
          </button>

        </div>

{isLoading && (
  <div className="mt-5 flex items-center gap-3 border-t
    border-white/10 pt-5 text-sm text-violet-300">
    <Sparkles size={16} className="animate-pulse" />
    <span>CareerPilot is thinking...</span>
  </div>
)}

{error && (
  <p role="alert" className="mt-4 text-sm text-red-400">
    {error}
  </p>
)}

{message && (
  <div className="mt-6 border-t border-white/10 pt-5">

    <div className="mb-3 flex items-center gap-2">
      <Sparkles size={16} className="text-violet-400" />

      <span className="text-sm font-medium text-violet-300">
        CareerPilot
      </span>
    </div>

    <div className="text-sm leading-7 text-zinc-300
    [&_p]:mb-3
    [&_strong]:font-semibold
    [&_strong]:text-white
    [&_ul]:my-3
    [&_ul]:list-disc
    [&_ul]:pl-6
    [&_ol]:my-3
    [&_ol]:list-decimal
    [&_ol]:pl-6
    [&_li]:mb-1
    [&_h2]:mb-3
    [&_h2]:text-lg
    [&_h2]:font-semibold
    [&_h3]:mb-2
    [&_h3]:font-semibold">

    <ReactMarkdown>{message}</ReactMarkdown>

    </div>

  </div>
)}
      </section>

      <section className="grid grid-cols-2 gap-4 lg:grid-cols-4">

        {stats.map(({ label, value, icon: Icon, colour }) => (
          <div
            key={label}
            className="rounded-xl border border-white/10 bg-[#121419] p-5"
          >
            <div className="flex items-center justify-between">
              <span className="text-sm text-zinc-400">
                {label}
              </span>

              <Icon size={18} className={colour} />
            </div>

            <p className="mt-4 text-3xl font-semibold tracking-tight">
              {value}
            </p>
          </div>
        ))}

      </section>

      <section>

        <div className="mb-5 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold">
              Recommended opportunities
            </h2>

            <p className="mt-1 text-sm text-zinc-500">
              Sample roles for your career preferences.
            </p>
          </div>

          <ArrowUpRight size={18} className="text-zinc-500" />
        </div>

        <div className="space-y-3">

          {jobs.map(job => (
            <article
              key={job.id}
              className="flex flex-wrap items-center justify-between
                gap-5 rounded-xl border border-white/10 bg-[#121419]
                p-5 transition-colors hover:border-white/20"
            >

              <div className="flex items-center gap-4">

                <div
                  className={`flex h-12 w-12 shrink-0 items-center
                    justify-center rounded-xl text-lg font-semibold
                    ${job.colour}`}
                >
                  {job.logo}
                </div>

                <div>
                  <h3 className="font-medium text-zinc-100">
                    {job.title}
                  </h3>

                  <p className="mt-1 text-sm text-zinc-400">
                    {job.company}
                  </p>

                  <div className="mt-2 flex flex-wrap items-center
                    gap-3 text-xs text-zinc-500">
                    <span className="flex items-center gap-1">
                      <MapPin size={13} />
                      {job.location}
                    </span>

                    <span>{job.salary}</span>
                  </div>
                </div>

              </div>

              <div className="flex flex-wrap items-center gap-5">

                <span
                  className={`rounded-full px-3 py-1 text-xs ${
                    job.sponsored
                      ? 'bg-emerald-500/10 text-emerald-400'
                      : 'bg-zinc-500/10 text-zinc-400'
                  }`}
                >
                  {job.sponsored
                    ? 'Sponsorship offered'
                    : 'Unconfirmed'}
                </span>

                <div className="text-right">
                  <p className="font-semibold text-violet-400">
                    {job.match}%
                  </p>
                  <p className="text-xs text-zinc-500">Match</p>
                </div>

                <button
                  onClick={() => toggleSave(job.id)}
                  aria-label={`Save ${job.title}`}
                  aria-pressed={savedJobs.includes(job.id)}
                  className="cursor-pointer rounded-lg p-2 hover:bg-white/5"
                >
                  <Bookmark
                    size={19}
                    className={
                      savedJobs.includes(job.id)
                        ? 'fill-violet-400 text-violet-400'
                        : 'text-zinc-500'
                    }
                  />
                </button>

              </div>
            </article>
          ))}

        </div>
      </section>
    </div>
  )
}