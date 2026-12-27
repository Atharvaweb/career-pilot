import AgentRun from './AgentRun'
import { useState } from 'react'
import { sendMessage, type ChatMessage } from '../lib/api'
import ReactMarkdown from 'react-markdown'
import { ArrowUp, Sparkles } from 'lucide-react'
import Recommendations from './Recommendations'

const suggestions = ['Find sponsored AI roles', 'Review my CV', 'Prepare for an interview']

export default function Overview() {
  const [prompt, setPrompt] = useState('')
  const [message, setMessage] = useState('')
  const [history, setHistory] = useState<ChatMessage[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState('')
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

      setHistory((previous) => [...previous, ...exchange].slice(-4))
      setMessage(reply)
      setPrompt('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reach CareerPilot.')
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-8">
      <header>
        <div className="flex items-center gap-3">
          <h1 className="text-3xl font-semibold tracking-tight">Welcome back, Atharva</h1>
        </div>

        <p className="mt-2 text-sm text-zinc-400">
          Here's what's happening with your job search.
        </p>
      </header>

      <section className="rounded-2xl border border-violet-400/20 bg-[#121419] p-5">
        <div className="mb-4 flex items-center gap-2">
          <Sparkles size={18} className="text-violet-400" />
          <span className="text-sm font-medium">Ask CareerPilot</span>
        </div>

        <textarea
          value={prompt}
          onChange={(event) => setPrompt(event.target.value)}
          placeholder="Find me AI engineering roles in the UK offering visa sponsorship..."
          aria-label="Ask CareerPilot"
          className="min-h-20 w-full resize-none bg-transparent text-sm
            text-zinc-200 outline-none placeholder:text-zinc-500"
        />

        <div className="flex items-center justify-between gap-3">
          <div className="flex flex-wrap gap-2">
            {suggestions.map((suggestion) => (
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

        <AgentRun question={prompt} disabled={isLoading} />

        {isLoading && (
          <div
            className="mt-5 flex items-center gap-3 border-t
    border-white/10 pt-5 text-sm text-violet-300"
          >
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

              <span className="text-sm font-medium text-violet-300">CareerPilot</span>
            </div>

            <div
              className="text-sm leading-7 text-zinc-300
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
    [&_h3]:font-semibold"
            >
              <ReactMarkdown>{message}</ReactMarkdown>
            </div>
          </div>
        )}
      </section>

      <Recommendations />
    </div>
  )
}
