import { useEffect, useState } from 'react'
import { ArrowUpRight, Check, Download, History, Plus, Trash2 } from 'lucide-react'

type Vacancy = {
  title: string
  company: string
  location: string
  url: string
  cover_letter?: string
}
type Item = Vacancy & {
  id: number
  version: number
  status: string
  updated: string
  letter: string
  next: string[]
  history: { action: string; occurred: string }[]
}

const button =
  'rounded-lg border border-white/15 px-3 py-2 text-sm transition hover:border-violet-400 disabled:opacity-40'
const primary =
  'rounded-lg bg-violet-600 px-3 py-2 text-sm text-white hover:bg-violet-500 disabled:opacity-40'
const actions: Record<string, string> = {
  Approved: 'Approve draft',
  Declined: 'Reject draft',
  Draft: 'Reopen for editing',
  Applied: 'Mark as applied',
  Interview: 'Interview',
  Offer: 'Offer received',
  Rejected: 'Employer declined',
}
const date = (value: string) =>
  new Date(value).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })

async function request<T>(path = '', method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch('/api/applications' + path, {
    method,
    cache: 'no-store',
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  const data = await response.json().catch(() => null)
  if (!response.ok || !data)
    throw new Error(
      typeof data?.detail === 'string'
        ? data.detail
        : 'Cannot reach the application tracker. Check FastAPI.',
    )
  return data
}

export function TrackJob({ job }: { job: Vacancy }) {
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  async function save() {
    setBusy(true)
    setMessage('')
    try {
      const { title, company, location, url, cover_letter } = job
      await request<Item>('', 'POST', {
        title,
        company,
        location,
        url,
        letter: cover_letter ?? '',
      })
      setMessage('Saved locally. Open Applications to review.')
    } catch (err) {
      setMessage(err instanceof Error ? err.message : 'Could not save.')
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="mt-3 flex flex-wrap items-center gap-3">
      <button
        className={button + ' flex items-center gap-1 text-violet-300'}
        onClick={save}
        disabled={busy}
      >
        <Plus size={15} />
        {busy
          ? 'Saving…'
          : job.cover_letter
            ? 'Save draft to Applications'
            : 'Track application'}
      </button>
      <span role="status" className="text-xs text-zinc-400">
        {message}
      </span>
    </div>
  )
}

function ApplicationCard({
  item,
  onChange,
}: {
  item: Item
  onChange: (value: Item | null) => void
}) {
  const [text, setText] = useState(item.letter)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const changed = text !== item.letter
  const editing = item.status === 'Draft'
  async function change(status: string) {
    if (
      status === 'Applied' &&
      !window.confirm(
        'Have you already submitted this application yourself? This only updates your tracker.',
      )
    )
      return
    if (
      status === 'remove' &&
      !window.confirm(
        'Delete this application, its letter and its history from this computer?',
      )
    )
      return
    setBusy(true)
    setError('')
    try {
      if (status === 'remove') {
        await request('/' + item.id + '?version=' + item.version, 'DELETE')
        onChange(null)
      } else {
        const updated = await request<Item>('/' + item.id, 'PUT', {
          version: item.version,
          letter: text,
          status,
        })
        onChange(updated)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update.')
    } finally {
      setBusy(false)
    }
  }
  function download() {
    const url = URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = 'Cover letter - ' + item.company.replace(/[^a-z0-9 -]/gi, '') + '.txt'
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return (
    <article className="rounded-2xl border border-white/10 bg-[#121419] p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="font-semibold text-white">{item.title}</h2>
          <p className="mt-1 text-sm text-zinc-300">
            {item.company} · {item.location}
          </p>
          <p className="mt-2 text-xs text-zinc-400">Updated {date(item.updated)}</p>
        </div>
        <div className="flex items-center gap-3">
          <span className="rounded-full bg-violet-500/15 px-3 py-1 text-xs font-medium text-violet-200">
            {item.status}
          </span>
          <a
            href={item.url}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-1 text-sm text-violet-300"
          >
            Vacancy <ArrowUpRight size={15} />
          </a>
        </div>
      </div>
      <details className="mt-4 border-t border-white/10 pt-4">
        <summary className="cursor-pointer text-sm font-medium text-zinc-200">
          {editing ? 'Review and edit cover letter' : 'View cover letter'}
        </summary>
        <textarea
          className="mt-4 min-h-64 w-full rounded-lg border border-white/10 bg-black/25 p-4 text-sm leading-6 text-zinc-200 focus:border-violet-400"
          aria-label={'Cover letter for ' + item.title}
          maxLength={20000}
          value={text}
          readOnly={!editing || busy}
          placeholder="Write or paste a draft here."
          onChange={(e) => setText(e.target.value)}
        />
        <div className="mt-2 flex flex-wrap items-center gap-3">
          {editing ? (
            <>
              <button
                disabled={busy || !changed}
                onClick={() => change('Draft')}
                className={primary}
              >
                Save edits
              </button>
              {changed && (
                <span className="text-xs text-amber-200">
                  Save edits before leaving or approving.
                </span>
              )}
            </>
          ) : (
            item.status !== 'Declined' && (
              <button className={button + ' flex items-center gap-2'} onClick={download}>
                <Download size={15} /> Download letter
              </button>
            )
          )}
        </div>
      </details>
      <div className="mt-4 flex flex-wrap items-center gap-2">
        {item.next.map((status) => (
          <button
            key={status}
            disabled={busy || changed || (status === 'Approved' && !text.trim())}
            onClick={() => change(status)}
            className={
              (status === 'Approved' || status === 'Applied' ? primary : button) +
              ' flex items-center gap-2'
            }
          >
            {status === 'Approved' && <Check size={15} />}
            {actions[status] ?? status}
          </button>
        ))}
        <button
          aria-label={'Delete ' + item.title}
          className="ml-auto rounded-lg p-2 text-zinc-400 hover:text-rose-300"
          onClick={() => change('remove')}
          disabled={busy}
        >
          <Trash2 size={17} />
        </button>
      </div>
      {error && (
        <p role="alert" className="mt-2 text-sm text-red-300">
          {error}
        </p>
      )}
      <details className="mt-4 text-xs text-zinc-400">
        <summary className="cursor-pointer">
          <History size={14} className="mr-1 inline" /> History ({item.history.length})
        </summary>
        {item.history.map((h, i) => (
          <p className="mt-2 border-l border-violet-400/40 pl-3" key={i}>
            {h.action} · {date(h.occurred)}
          </p>
        ))}
      </details>
    </article>
  )
}

export default function Applications() {
  const [items, setItems] = useState<Item[]>([])
  const [status, setStatus] = useState('All')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    let live = true
    request<Item[]>()
      .then((rows) => {
        if (live) setItems(rows)
      })
      .catch((err) => {
        if (live) setError(err.message)
      })
      .finally(() => {
        if (live) setLoading(false)
      })
    return () => {
      live = false
    }
  }, [])
  const summary = [
    ['Tracked', items.length],
    ['To review', items.filter((i) => i.status === 'Draft').length],
    ['Approved', items.filter((i) => i.status === 'Approved').length],
    ['Interviews', items.filter((i) => i.status === 'Interview').length],
  ]
  const statuses = ['All', ...new Set(items.map((i) => i.status))]
  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">Applications</h1>
        <p className="mt-2 text-sm text-zinc-400">
          Review each draft before using it. Approval saves your decision locally. You submit
          the application yourself.
        </p>
      </header>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {summary.map(([label, count]) => (
          <div key={label} className="rounded-xl border border-white/10 bg-[#121419] p-5">
            <p className="text-sm text-zinc-400">{label}</p>
            <p className="mt-3 text-3xl font-semibold">{loading || error ? '—' : count}</p>
          </div>
        ))}
      </div>
      {loading ? (
        <p role="status">Loading applications…</p>
      ) : error ? (
        <p role="alert">{error}</p>
      ) : !items.length ? (
        <p className="rounded-xl border border-dashed border-white/15 p-8 text-center text-zinc-400">
          In Overview, select Track application on a recommendation or save a draft from an
          agent run.
        </p>
      ) : (
        <>
          <div className="flex items-center justify-between">
            <h2 className="font-semibold">Your applications</h2>
            <select
              aria-label="Filter by status"
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="rounded-lg border border-white/10 bg-[#121419] p-2 text-sm"
            >
              {statuses.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </div>
          {items.map((item) => (
            <div key={item.id} hidden={status !== 'All' && status !== item.status}>
              <ApplicationCard
                key={item.version}
                item={item}
                onChange={(updated) => {
                  setStatus('All')
                  setItems((old) =>
                    updated
                      ? [updated, ...old.filter((row) => row.id !== item.id)]
                      : old.filter((row) => row.id !== item.id),
                  )
                }}
              />
            </div>
          ))}
        </>
      )}
    </div>
  )
}
