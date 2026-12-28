import {
  LayoutDashboard,
  MessageSquare,
  Compass,
  BriefcaseBusiness,
  FileText,
  Workflow,
  Activity,
  Settings,
  Orbit,
} from 'lucide-react'

const navigation = [
  { label: 'Overview', icon: LayoutDashboard },
  { label: 'Assistant', icon: MessageSquare },
  { label: 'Discover', icon: Compass },
  { label: 'Applications', icon: BriefcaseBusiness },
  { label: 'Documents', icon: FileText },
  { label: 'Automations', icon: Workflow },
  { label: 'Activity', icon: Activity },
]

type SidebarProps = {
  name: string
  activePage: string
  onNavigate: (page: string) => void
}

export default function Sidebar({
  name,
  activePage,
  onNavigate,
}: SidebarProps) {
  const parts = name.split(/\s+/)
  const initials = name
    ? (parts[0][0] + (parts.length > 1 ? parts[parts.length - 1][0] : '')).toUpperCase()
    : 'CP'

  return (
    <aside className="flex h-screen w-60 shrink-0 flex-col border-r border-white/10 bg-[#101216]">

      <div className="flex items-center gap-3 px-6 py-7">
        <Orbit className="text-violet-400" size={26} />
        <span className="text-xl font-semibold tracking-tight">
          CareerPilot
        </span>
      </div>

      <nav className="flex-1 space-y-1 px-3">
        <p className="mb-3 px-3 text-xs font-medium text-zinc-500">
          Workspace
        </p>

        {navigation.map(({ label, icon: Icon }) => (
          <button
            key={label}
            onClick={() => onNavigate(label)}
            className={`flex w-full cursor-pointer items-center gap-3
              rounded-lg px-3 py-2.5 text-sm transition-colors ${
                activePage === label
                  ? 'bg-violet-500/10 text-violet-300'
                  : 'text-zinc-400 hover:bg-white/5 hover:text-white'
              }`}
          >
            <Icon size={18} strokeWidth={1.7} />
            {label}
          </button>
        ))}
      </nav>

      <div className="space-y-3 border-t border-white/10 p-4">
        <button
          onClick={() => onNavigate('Settings')}
          className="flex w-full cursor-pointer items-center gap-3
            rounded-lg px-2 py-2 text-sm text-zinc-400
            hover:bg-white/5 hover:text-white"
        >
          <Settings size={18} />
          Settings
        </button>

        <div className="flex items-center gap-3 px-2">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center
            rounded-full bg-violet-500/20 text-sm font-medium
            text-violet-300">
            {initials}
          </div>

          <div className="min-w-0">
            <p className="truncate text-sm font-medium" title={name}>{name || 'Your profile'}</p>
            <p className="text-xs text-zinc-500">
              Personal workspace
            </p>
          </div>
        </div>
      </div>

    </aside>
  )
}