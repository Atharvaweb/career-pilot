import { useState } from 'react'
import Sidebar from './components/Sidebar'
import Overview from './pages/Overview'

export default function App() {
  const [activePage, setActivePage] = useState('Overview')

  return (
    <div className="flex h-screen overflow-hidden">

      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
      />

      <main className="min-w-0 flex-1 overflow-y-auto p-6 lg:p-10">

        {activePage === 'Overview' ? (
          <Overview />
        ) : (
          <div>
            <h1 className="text-3xl font-semibold tracking-tight">
              {activePage}
            </h1>
          </div>
        )}

      </main>
    </div>
  )
}