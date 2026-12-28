import { useEffect, useRef, useState } from 'react'
import { Activity, Documents, Settings, preferences } from './pages/Workspace'
import Automations from './pages/Automations'
import Applications from './pages/Applications'
import Sidebar from './components/Sidebar'
import Overview from './pages/Overview'

export default function App() {
  const [activePage, setActivePage] = useState(
    () => preferences().start
  )

  const [revision, revise] = useState(0)
  const refresh = () => revise(v => v + 1)

  const [name, setName] = useState('')
  const [profileVersion, bumpProfile] = useState(0)

  function profileChanged() {
    setName('')
    bumpProfile(v => v + 1)
  }

  useEffect(() => {
    const controller = new AbortController()

    async function loadName() {
      try {
        const res = await fetch('/api/profile', {
          signal: controller.signal,
          cache: 'no-store'
        })

        if (res.status === 404) return
        if (!res.ok) throw new Error('Profile request failed')

        const value = (await res.json())?.profile?.name

        if (!controller.signal.aborted && typeof value === 'string') {
          setName(value.trim())
        }
      } catch (error) {
        if (!controller.signal.aborted) console.warn(error)
      }
    }

    void loadName()
    return () => controller.abort()
  }, [profileVersion])

  const main = useRef<HTMLElement>(null)

  useEffect(() => {
    main.current?.scrollTo(0, 0)
  }, [activePage])

  const dashboard = [
    'Overview',
    'Assistant',
    'Discover',
  ].includes(activePage)

  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar name={name}
        activePage={activePage}
        onNavigate={setActivePage}
      />

      <main
        ref={main}
        className="min-w-0 flex-1 overflow-y-auto p-5 md:p-8 lg:p-10"
      >
        <div className="mx-auto w-full max-w-6xl">

          <div hidden={!dashboard}>
            <Overview key={profileVersion} name={name} page={activePage} revision={revision} />
          </div>

          {activePage === 'Applications' ? (
            <Applications />
          ) : activePage === 'Automations' ? (
            <Automations />
          ) : dashboard ? null : (
            <div className="space-y-8">
              <header>
                <h1 className="text-3xl font-semibold tracking-tight">
                  {activePage}
                </h1>

                <p className="mt-2 text-sm text-zinc-400">
                  {activePage === 'Documents' &&
                    'Manage your CV and extracted candidate profile.'}

                  {activePage === 'Activity' &&
                    'Review your job discovery and application history.'}

                  {activePage === 'Settings' &&
                    'Personalise your CareerPilot workspace.'}
                </p>
              </header>

              {activePage === 'Documents' && (
                <Documents refresh={profileChanged} />
              )}

              {activePage === 'Activity' && <Activity />}

              {activePage === 'Settings' && (
                <Settings refresh={refresh} />
              )}
            </div>
          )}

        </div>
      </main>
    </div>
  )
}