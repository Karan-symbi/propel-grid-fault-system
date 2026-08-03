import { NavLink } from 'react-router-dom'

const links = [
  { to: '/', label: 'Dashboard', icon: '⚡' },
  { to: '/incidents', label: 'Incidents', icon: '🎫' },
  { to: '/telemetry', label: 'Telemetry', icon: '📡' },
  { to: '/network', label: 'Network', icon: '🔌' },
  { to: '/simulator', label: 'Simulator', icon: '🧪' },
]

export default function Sidebar() {
  return (
    <aside className="flex w-56 flex-col bg-sidebar-bg border-r border-grid-border card-shadow-md">
      {/* Brand */}
      <div className="flex items-center gap-2.5 px-5 py-4 border-b border-grid-border">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-grid-accent text-white text-sm font-bold">
          ⚡
        </div>
        <div>
          <h1 className="text-sm font-bold tracking-tight text-grid-text leading-tight">
            Propel Grid
          </h1>
          <p className="text-[10px] text-grid-text-dim leading-tight">Fault Localization</p>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-4 space-y-0.5">
        {links.map((link) => (
          <NavLink
            key={link.to}
            to={link.to}
            end={link.to === '/'}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-sidebar-active text-grid-accent'
                  : 'text-grid-text-muted hover:bg-sidebar-hover hover:text-grid-text'
              }`
            }
          >
            <span className="text-base">{link.icon}</span>
            {link.label}
          </NavLink>
        ))}
      </nav>

      {/* Footer */}
      <div className="border-t border-grid-border px-5 py-3">
        <p className="text-xs text-grid-text-dim">Propel Grid v1.0</p>
      </div>
    </aside>
  )
}
