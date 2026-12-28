import { useEffect, useState } from 'react'

const panel = 'rounded-2xl border border-white/10 bg-[#121419] p-5 space-y-4'
const button =
  'rounded-lg bg-violet-600 px-4 py-2 text-sm font-medium hover:bg-violet-500 disabled:opacity-50'
export const field =
  'rounded-lg border border-white/15 bg-[#101116] px-3 py-2 text-sm text-zinc-100 focus:border-violet-400'
const key = 'careerpilot.preferences.v1'
const defaults = { start: 'Overview', city: '', offered: false }
export function preferences() {
  try {
    return {
      ...defaults,
      ...JSON.parse(localStorage.getItem(key) || '{}'),
    } as typeof defaults
  } catch {
    return defaults
  }
}
type Profile = {
  filename: string
  profile: {
    name?: string
    location?: string
    technical_skills?: string[]
    education?: { degree: string; institution: string }[]
    experience?: { company: string; role: string }[]
    projects?: { name: string }[]
  }
}
async function api(path: string, options: RequestInit = {}) {
  const res = await fetch('/api/' + path, { cache: 'no-store', ...options })
  if (path === 'profile' && res.status === 404 && !options.method) return null
  const data = await res.json().catch(() => null)
  if (!res.ok || !data)
    throw Error(
      typeof data?.detail === 'string'
        ? data.detail
        : 'Request failed. Check FastAPI and the Vite proxy.',
    )
  return data
}
export function Documents({ refresh }: { refresh: () => void }) {
  const [data, set] = useState<Profile | null>(null)
  const [busy, wait] = useState(true)
  const [note, say] = useState('')
  const [file, select] = useState<File>()
  useEffect(() => {
    let live = true
    api('profile')
      .then((v) => {
        if (live) set(v)
      })
      .catch((e) => {
        if (live) say(e.message)
      })
      .finally(() => {
        if (live) wait(false)
      })
    return () => {
      live = false
    }
  }, [])
  async function update(remove = false) {
    if (
      remove &&
      !window.confirm(
        'Delete your saved CV profile and clear recommendations? Tracked applications and bookmarks remain.',
      )
    )
      return
    if (
      !remove &&
      (!file ||
        !file.name.toLowerCase().endsWith('.pdf') ||
        !file.size ||
        file.size > 5242880)
    )
      return say('Choose a non-empty PDF up to 5 MB.')
    if (
      !remove &&
      data &&
      !window.confirm(
        'Replace your saved profile and clear the old recommendations?',
      )
    )
      return
    wait(true)
    say(
      remove
        ? 'Removing profile…'
        : 'Extracting your profile. Keep this page open…',
    )
    try {
      if (remove) {
        await api('profile', { method: 'DELETE' })
        set(null)
        say('Profile removed.')
      } else if (file) {
        const body = new FormData()
        body.append('file', file)
        const result = await api('cv/upload', { method: 'POST', body })
        set(result)
        say('Profile saved. Open Discover and refresh matches.')
      }
      refresh()
    } catch (e) {
      say(e instanceof Error ? e.message : 'Update failed.')
    } finally {
      wait(false)
    }
  }
  const p = data?.profile
  return (
    <div className="space-y-5">
      <div className={panel}>
        <h2 className="font-semibold">Candidate CV</h2>
        <p className="text-sm text-zinc-400">
          Upload a text-based PDF up to 5 MB. Review the extracted details
          before using them.
        </p>
        <div className="flex flex-wrap items-center gap-4">
          <input
            className="max-w-full text-sm file:mr-3 file:text-violet-300"
            aria-label="Select CV"
            type="file"
            accept=".pdf"
            disabled={busy}
            onChange={(e) => select(e.target.files?.[0])}
          />
          <button
            disabled={busy || !file}
            className={button}
            onClick={() => update()}
          >
            {data ? 'Replace profile' : 'Upload CV'}
          </button>
        </div>
        <p role="status" className="text-sm text-violet-200">
          {note || (busy ? 'Loading…' : data?.filename || 'No saved CV yet.')}
        </p>
      </div>
      {p && (
        <section className={panel}>
          <h2 className="text-xl font-semibold">{p.name || 'Saved profile'}</h2>
          <p>{p.location}</p>
          {Object.entries({
            Experience: p.experience?.map((x) => x.role + ' · ' + x.company),
            Education: p.education?.map(
              (x) => x.degree + ' · ' + x.institution,
            ),
            Projects: p.projects?.map((x) => x.name),
          }).map(([title, items]) => (
            <div key={title}>
              <h3 className="mb-2 text-sm text-violet-300">{title}</h3>
              {items?.map((v, i) => (
                <p className="mb-1 text-sm" key={i}>
                  {v}
                </p>
              ))}
            </div>
          ))}
          <div className="flex flex-wrap gap-2">
            {p.technical_skills?.map((v, i) => (
              <span key={i} className="rounded-md bg-white/5 px-2 py-1 text-xs">
                {v}
              </span>
            ))}
          </div>
          <button
            disabled={busy}
            onClick={() => update(true)}
            className="text-sm text-rose-300"
          >
            Delete saved profile
          </button>
        </section>
      )}
    </div>
  )
}
type Row = { at: number; title: string; detail: string }
type Run = {
  started: number
  source: string
  state: string
  total: number | null
  detail: string
}
type Application = {
  title: string
  company: string
  history: { occurred: string; action: string }[]
}
export function Activity() {
  const [rows, set] = useState<Row[]>([])
  const [note, say] = useState('Loading…')
  useEffect(() => {
    let live = true
    Promise.allSettled([api('discovery'), api('applications')]).then(
      ([d, a]) => {
        if (!live) return
        const runs: Run[] = d.status === 'fulfilled' ? d.value.runs : []
        const jobs: Application[] = a.status === 'fulfilled' ? a.value : []
        const all: Row[] = [
          ...runs.map((r) => ({
            at: r.started * 1000,
            title: r.source + ' discovery · ' + r.state,
            detail: r.total == null ? r.detail : r.total + ' matches',
          })),
          ...jobs.flatMap((j) =>
            j.history.map((h) => ({
              at: Date.parse(h.occurred),
              title: j.title + ' · ' + j.company,
              detail: h.action,
            })),
          ),
        ]
        set(all.sort((x, y) => y.at - x.at))
        say(
          d.status === 'rejected' || a.status === 'rejected'
            ? 'Some history could not be loaded. Check FastAPI.'
            : all.length
              ? ''
              : 'Track a job or run discovery to see activity here.',
        )
      },
    )
    return () => {
      live = false
    }
  }, [])
  return (
    <section className={panel}>
      <p className="text-sm text-zinc-400">
        Discovery runs and tracked applications · Open this page again to
        refresh.
      </p>
      {note && <p role="status">{note}</p>}
      {rows.map((r, i) => (
        <div
          key={i}
          className="flex flex-wrap justify-between gap-3 border-t border-white/10 pt-4"
        >
          <div>
            <p className="font-medium">{r.title}</p>
            <p className="mt-1 text-sm text-violet-300">{r.detail}</p>
          </div>
          <time className="text-xs text-zinc-400">
            {new Date(r.at).toLocaleString('en-GB')}
          </time>
        </div>
      ))}
    </section>
  )
}
export function Settings({ refresh }: { refresh: () => void }) {
  const [p, set] = useState(preferences)
  const [note, say] = useState('')
  return (
    <form
      className={panel}
      onChange={() => say('')}
      onSubmit={(e) => {
        e.preventDefault()
        try {
          localStorage.setItem(key, JSON.stringify(p))
          refresh()
          say('Saved on this browser. Your start page applies on reload.')
        } catch {
          say('Browser storage unavailable.')
        }
      }}
    >
      <h2 className="font-semibold">Workspace preferences</h2>
      <label className="block text-sm">
        Start page
        <select
          className={field + ' mt-2 block'}
          value={p.start}
          onChange={(e) => set({ ...p, start: e.target.value })}
        >
          {[
            'Overview',
            'Assistant',
            'Discover',
            'Applications',
            'Documents',
            'Automations',
            'Activity',
          ].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </label>
      <label className="block text-sm">
        Default Discover location
        <input
          className={field + ' mt-2 block'}
          placeholder="All locations"
          value={p.city}
          onChange={(e) => set({ ...p, city: e.target.value })}
        />
      </label>
      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={p.offered}
          onChange={(e) => set({ ...p, offered: e.target.checked })}
        />
        Show only roles offering sponsorship by default in Discover
      </label>
      <p className="text-xs text-zinc-400">
        Filters apply to your shortlist and bookmarks. The daily search schedule
        stays unchanged.
      </p>
      <button className={button}>Save preferences</button>
      <p role="status" className="text-sm text-violet-200">
        {note}
      </p>
    </form>
  )
}
