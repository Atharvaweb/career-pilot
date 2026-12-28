import { Activity, Documents, Settings, preferences } from './pages/Workspace'
import { useEffect, useRef } from 'react'
import Automations from './pages/Automations'
import Applications from './pages/Applications'
import { useState } from 'react'
import Sidebar from './components/Sidebar'
import Overview from './pages/Overview'

export default function App() {
  const [activePage, setActivePage] = useState(() => preferences().start)
  const [revision, revise] = useState(0)
  const refresh = () => revise(v => v + 1)
  const main = useRef<HTMLElement>(null)
  useEffect(() => { main.current?.scrollTo(0, 0) }, [activePage])
  const dashboard = ['Overview', 'Assistant', 'Discover'].includes(activePage)

  return (
    <div className="flex h-screen overflow-hidden">

      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
      />

      <main ref={main} className="min-w-0 flex-1 overflow-y-auto p-6 lg:p-10">

        <div hidden={!dashboard}>
          <Overview page={activePage} revision={revision} />
        </div>
        {activePage === 'Applications' ? (
          <Applications />
        ) : activePage === 'Automations' ? (
          <Automations />
        ) : dashboard ? null : (
          <div>
            <h1 className="text-3xl font-semibold tracking-tight">
              {activePage}
            </h1>
            <div className="mt-6 max-w-4xl">
              {activePage === 'Documents' && <Documents refresh={refresh} />}
              {activePage === 'Activity' && <Activity />}
              {activePage === 'Settings' && <Settings refresh={refresh} />}
            </div>
          </div>
        )}

      </main>
    </div>
  )
}