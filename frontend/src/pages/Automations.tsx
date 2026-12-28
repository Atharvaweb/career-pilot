import { useEffect, useState } from 'react'
import { Clock, Play } from 'lucide-react'

type Run = {
  id: number
  started: number
  state: string
  source: string
  detail: string
  total: number | null
  offered: number | null
  added: number | null
}
type Snapshot = {
  clock: string
  enabled: boolean
  server: string
  last_day: string
  runs: Run[]
}

async function api(method = 'GET', body?: object) {
  const res = await fetch(
    '/api/discovery' + (method === 'POST' ? '/run' : ''),
    {
      method,
      cache: 'no-store',
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    },
  )
  const data = await res.json().catch(() => null)
  if (!res.ok || !data)
    throw new Error(
      typeof data?.detail === 'string'
        ? data.detail
        : 'Check the backend and try again.',
    )
  return data
}

export default function Automations() {
  const [data, setData] = useState<Snapshot>()
  const [clock, setClock] = useState<string>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [offline, setOffline] = useState(false)
  const running = data?.runs[0]?.state === 'Running'
  useEffect(() => {
    if (busy) return
    let live = true
    let timer: number
    async function poll() {
      try {
        const result: Snapshot = await api()
        if (live) {
          setData(result)
          setOffline(false)
        }
      } catch {
        if (live) setOffline(true)
      } finally {
        if (live) timer = window.setTimeout(poll, running ? 2500 : 15000)
      }
    }
    void poll()
    return () => {
      live = false
      clearTimeout(timer)
    }
  }, [running, busy])

  async function act(enabled?: boolean) {
    if (!data) return
    setBusy(true)
    setError('')
    try {
      if (enabled === undefined) await api('POST')
      else {
        setData(
          await api('PUT', {
            enabled,
            clock: enabled ? (clock ?? data.clock) : data.clock,
          }),
        )
        setClock(undefined)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Try again.')
    } finally {
      setBusy(false)
    }
  }

  const primary =
    'rounded-lg bg-violet-600 px-4 py-2 text-sm text-white hover:bg-violet-500 disabled:opacity-50'
  const secondary =
    'rounded-lg border border-white/15 px-4 py-2 text-sm hover:border-violet-400 disabled:opacity-50'
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">Automations</h1>
        <p className="mt-2 text-sm text-zinc-400">
          Refresh your CV matches daily. Applications stay under your control.
        </p>
      </header>
      {offline && (
        <p role="alert">Cannot reach discovery. Check FastAPI. Retrying…</p>
      )}
      {error && (
        <p className="text-rose-300" role="alert">
          {error}
        </p>
      )}
      {!data && !offline && <p>Loading schedule…</p>}
      {data && (
        <>
          <section className="space-y-5 rounded-2xl border border-white/10 bg-[#121419] p-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="flex items-center gap-2 font-semibold">
                <Clock size={18} className="text-violet-400" />
                Daily job discovery
              </h2>
              <span
                className={data.enabled ? 'text-emerald-300' : 'text-zinc-400'}
              >
                {data.enabled ? 'Daily at ' + data.clock : 'Paused'}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <input
                aria-label="Daily refresh time"
                className="rounded-lg border border-white/15 bg-zinc-900 px-3 py-2 text-sm [color-scheme:dark]"
                type="time"
                value={clock ?? data.clock}
                onChange={(e) => setClock(e.target.value)}
              />
              <button
                className={primary}
                disabled={
                  busy ||
                  !(clock ?? data.clock) ||
                  (data.enabled && (clock ?? data.clock) === data.clock)
                }
                onClick={() => act(true)}
              >
                {data.enabled ? 'Save time' : 'Enable daily'}
              </button>
              {data.enabled && (
                <button
                  className={secondary}
                  disabled={busy}
                  onClick={() => act(false)}
                >
                  Pause
                </button>
              )}
              <button
                className={secondary + ' flex items-center gap-2'}
                disabled={busy || running}
                onClick={() => act()}
              >
                <Play size={14} />
                {running ? 'Refreshing…' : 'Run now'}
              </button>
            </div>
            <p className="text-sm leading-6 text-zinc-400">
              Backend clock · {data.server}. Keep FastAPI running. A missed run
              starts when the server returns later that day. Enabling after the
              selected time can start a run immediately.
            </p>
            {data.last_day && (
              <p className="text-xs text-zinc-400">
                Last daily attempt · {data.last_day}
              </p>
            )}
          </section>
          <section>
            <h2 className="font-semibold">Run history</h2>
            <p className="mt-2 text-sm text-zinc-400">
              New counts links absent from the previous shortlist. Open Overview
              for the latest matches.
            </p>
            <div
              className="mt-4 divide-y divide-white/10 rounded-xl border border-white/10 bg-[#121419]"
              aria-live="polite"
            >
              {!data.runs.length && (
                <p className="p-5 text-sm text-zinc-400">
                  No runs yet. Try Run now to check your setup.
                </p>
              )}
              {data.runs.map((r) => (
                <div key={r.id} className="space-y-2 p-5 text-sm">
                  <div className="flex flex-wrap justify-between gap-2">
                    <span>
                      {r.source} ·{' '}
                      {new Date(r.started * 1000).toLocaleString('en-GB')}
                    </span>
                    <span
                      className={
                        r.state === 'Completed'
                          ? 'text-emerald-300'
                          : 'text-amber-300'
                      }
                    >
                      {r.state}
                    </span>
                  </div>
                  {r.total !== null && (
                    <p>
                      {r.total} matches · {r.added} new · {r.offered} offering
                      sponsorship
                    </p>
                  )}
                  {r.detail && <p className="text-zinc-400">{r.detail}</p>}
                </div>
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  )
}
