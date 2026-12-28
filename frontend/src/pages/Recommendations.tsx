import { preferences, field } from './Workspace'
import { TrackJob } from './Applications'
import { useEffect, useState } from 'react'
import {
  ArrowUpRight,
  Bookmark,
  BriefcaseBusiness,
  CheckCircle2,
  MapPin,
  RefreshCw,
  Building2,
} from 'lucide-react'

type Job = {
  rank: number
  company: string
  title: string
  location: string
  url: string
  skills: string[]
  status: string
  evidence: string | null
}

type Results = { jobs: Job[]; updated: string | null }
const key = 'careerpilot.saved.v1'

function readSaved(): Job[] {
  try {
    const items = JSON.parse(localStorage.getItem(key) ?? '[]')
    return Array.isArray(items)
      ? items.filter((j) => typeof j?.url === 'string' && Array.isArray(j.skills))
      : []
  } catch {
    return []
  }
}

async function requestJobs(refresh: boolean, signal?: AbortSignal): Promise<Results> {
  const response = await fetch(
    refresh ? '/api/recommendations/refresh' : '/api/recommendations',
    {
      method: refresh ? 'POST' : 'GET',
      signal,
      cache: 'no-store',
    },
  )
  const data = await response.json().catch(() => null)
  if (!response.ok || !Array.isArray(data?.jobs)) {
    throw new Error(
      data?.detail || 'Cannot load recommendations. Check that FastAPI is running.',
    )
  }
  return data
}

const badge: Record<string, string> = {
  Offered: 'text-emerald-300 bg-emerald-500/10',
  Conditional: 'text-amber-300 bg-amber-500/10',
  Unavailable: 'text-rose-300 bg-rose-500/10',
}

export default function Recommendations({discover = false}: {discover?: boolean}) {
  const [query, setQuery] = useState('')
  const [city, setCity] = useState(() => preferences().city)
  const [offered, setOffered] = useState(() => preferences().offered)
  const [results, setResults] = useState<Results>({ jobs: [], updated: null })
  const [saved, setSaved] = useState(readSaved)
  const [savedOnly, setSavedOnly] = useState(false)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    const signal = controller.signal
    requestJobs(false, signal)
      .then((data) => {
        if (!signal.aborted) setResults(data)
      })
      .catch((err) => {
        if (!signal.aborted) setError(err.message)
      })
      .finally(() => {
        if (!signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [])

  // Re-read the local cache without starting another ranking job.
  useEffect(() => {
    if (busy || loading) return
    const controller = new AbortController()
    async function syncCache() {
      if (document.hidden) return
      try {
        const data = await requestJobs(false, controller.signal)
        if (!controller.signal.aborted) {
          setResults(data)
        }
      } catch { /* Keep the current results during a backend restart. */ }
    }
    const timer = window.setInterval(syncCache, 15000)
    window.addEventListener('focus', syncCache)
    return () => {
      controller.abort()
      clearInterval(timer)
      window.removeEventListener('focus', syncCache)
    }
  }, [busy, loading])

  async function refresh() {
    setBusy(true)
    setError('')
    try {
      setResults(await requestJobs(true))
      setSavedOnly(false)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Refresh failed. Try again.')
    } finally {
      setBusy(false)
    }
  }

  function toggle(job: Job) {
    const next = saved.some((s) => s.url === job.url)
      ? saved.filter((s) => s.url !== job.url)
      : [job, ...saved]
    try {
      localStorage.setItem(key, JSON.stringify(next))
      setSaved(next)
    } catch {
      setError('Browser storage is unavailable. Could not change your bookmarks.')
    }
  }

  const { jobs, updated } = results
  const source = savedOnly ? saved.map((s) => jobs.find((j) => j.url === s.url) ?? s) : jobs
  const visible = discover ? source.filter(job =>
    [job.title,job.company,...job.skills].join(' ').toLowerCase().includes(query.trim().toLowerCase())
    && job.location.toLowerCase().includes(city.trim().toLowerCase())
    && (!offered || job.status === 'Offered')
  ) : source
  const stats = [
    {
      label: 'Ranked jobs',
      value: jobs.length,
      icon: BriefcaseBusiness,
      colour: 'text-violet-400',
    },
    {
      label: 'Sponsorship offered',
      value: jobs.filter((j) => j.status === 'Offered').length,
      icon: CheckCircle2,
      colour: 'text-emerald-400',
    },
    { label: 'Saved jobs', value: saved.length, icon: Bookmark, colour: 'text-blue-400' },
    {
      label: 'Employers in top results',
      value: new Set(jobs.map((j) => j.company)).size,
      icon: Building2,
      colour: 'text-amber-400',
    },
  ]

  return (
    <>
       {discover ? <section className="space-y-4 rounded-2xl border border-white/10 bg-[#121419] p-5">
        <div className="flex flex-wrap gap-3">
          <input type="search" aria-label="Role, employer or skill" className={field+' min-w-0 flex-1'} placeholder="Role, employer or skill" value={query} onChange={e=>setQuery(e.target.value)} />
          <input type="search" aria-label="Location" className={field} placeholder="Location" value={city} onChange={e=>setCity(e.target.value)} />
        </div>
        <div className="flex flex-wrap items-center gap-4 text-sm">
          <label className="flex items-center gap-2"><input type="checkbox" checked={offered} onChange={e=>setOffered(e.target.checked)} />Sponsorship offered</label>
          <button className="text-violet-300" onClick={()=>{setQuery(''); setCity(''); setOffered(false)}}>Clear filters</button>
          <span role="status" className="ml-auto text-zinc-400">{visible.length} of {source.length} roles</span>
        </div>
      </section> : <section className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {stats.map(({ label, value, icon: Icon, colour }) => (
          <div key={label} className="rounded-xl border border-white/10 bg-[#121419] p-5">
            <div className="flex items-center justify-between gap-2 text-sm text-zinc-400">
              {label}
              <Icon size={18} className={colour} />
            </div>
            <p className="mt-4 text-3xl font-semibold">
              {!updated && label !== 'Saved jobs' ? '—' : value}
            </p>
          </div>
        ))}
      </section>}
      <section className="mt-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold">Recommended opportunities</h2>
            <p role="status" className="mt-1 text-sm text-zinc-400">
              {busy
                ? 'Ranking vacancies and checking sponsorship…'
                : loading
                  ? 'Loading saved results…'
                  : updated
                    ? 'Last refreshed ' + new Date(updated).toLocaleString('en-GB')
                    : 'Refresh to rank jobs against your saved CV.'}
            </p>
          </div>
          <div className="flex flex-wrap gap-2 text-sm">
            <button
              onClick={() => setSavedOnly(!savedOnly)}
              aria-pressed={savedOnly}
              className="rounded-lg border border-white/15 px-3 py-2 hover:bg-white/5"
            >
              {savedOnly ? 'Show ranked jobs' : 'Saved (' + saved.length + ')'}
            </button>
            <button
              onClick={refresh}
              disabled={busy || loading}
              className="flex items-center gap-2 rounded-lg bg-violet-600 px-4 py-2 font-medium text-white hover:bg-violet-500 disabled:opacity-60"
            >
              <RefreshCw size={15} className={busy ? 'animate-spin' : ''} />
              {busy ? 'Refreshing…' : 'Refresh matches'}
            </button>
          </div>
        </div>
        {error && (
          <p role="alert" className="text-sm text-rose-300">
            {error}
          </p>
        )}
        {savedOnly && (
          <p className="text-xs text-zinc-400">
            Bookmarks stay in this browser. Older vacancies may have closed.
          </p>
        )}
        {!visible.length && !loading && !busy && !error && (
          <p className="rounded-xl border border-dashed border-white/15 p-8 text-center text-sm text-zinc-400">
            {discover && source.length ? 'No matches. Try clearing your filters.' : savedOnly
              ? 'Bookmark a job to see it here.'
              : updated
                ? 'No vacancies passed the location and seniority filters.'
                : 'Your shortlist will appear here.'}
          </p>
        )}
        {visible.map((job) => {
          const marked = saved.some((s) => s.url === job.url)
          return (
            <article
              key={job.url}
              className="rounded-xl border border-white/10 bg-[#121419] p-5 hover:border-violet-400/30"
            >
              <div className="flex items-start gap-4">
                <span className="rounded-xl bg-violet-500/10 p-3 font-semibold text-violet-300">
                  {savedOnly ? job.company[0] : '#' + job.rank}
                </span>
                <div className="min-w-0 flex-1">
                  <h3 className="font-semibold text-zinc-100">{job.title}</h3>
                  <p className="mt-1 text-sm text-zinc-300">{job.company}</p>
                  <p className="mt-2 flex gap-1 text-xs text-zinc-400">
                    <MapPin size={14} className="shrink-0" />
                    {job.location}
                  </p>
                </div>
                <button
                  onClick={() => toggle(job)}
                  aria-pressed={marked}
                  aria-label={(marked ? 'Remove bookmark for ' : 'Save ') + job.title}
                  className="rounded-lg p-2 hover:bg-white/5"
                >
                  <Bookmark
                    size={19}
                    className={marked ? 'fill-violet-400 text-violet-400' : 'text-zinc-400'}
                  />
                </button>
              </div>
              {job.skills.length > 0 && (
                <div className="mt-4 flex flex-wrap gap-2">
                  {job.skills.map((skill) => (
                    <span
                      key={skill}
                      className="rounded-md bg-white/5 px-2 py-1 text-xs text-zinc-300"
                    >
                      {skill}
                    </span>
                  ))}
                </div>
              )}
              <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-white/5 pt-4">
                <span
                  className={
                    'rounded-full px-3 py-1 text-xs ' +
                    (badge[job.status] ?? 'bg-zinc-500/10 text-zinc-300')
                  }
                >
                  Sponsorship · {job.status}
                </span>
                {job.url.startsWith('https://') && (
                  <a
                    href={job.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center gap-1 text-sm font-medium text-violet-300 hover:underline"
                  >
                    View vacancy <ArrowUpRight size={15} />
                  </a>
                )}
              </div>
              {job.evidence && (
                <details className="mt-3 text-sm text-zinc-400">
                  <summary className="cursor-pointer">Read the employer’s wording</summary>
                  <blockquote className="mt-2 border-l-2 border-violet-400/50 pl-3">
                    {job.evidence}
                  </blockquote>
                </details>
              )}
            <TrackJob job={job} />
            </article>
          )
        })}
        {visible.length > 0 && (
          <p className="text-xs text-zinc-400">
            Skills indicate mentions in the advert. Verify sponsorship terms on the employer’s
            page.
          </p>
        )}
      </section>
    </>
  )
}
