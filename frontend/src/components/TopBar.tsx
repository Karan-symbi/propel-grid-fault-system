import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchStats, type Stats } from '../api/stats'

// Network health thresholds (based on open incidents vs total poles as a proxy).
// BACKEND DEPENDENCY: /stats currently lacks energized_poles and dark_poles.
// Until those fields are added, we use open_incidents/total_poles as a rough
// proxy — this is labeled clearly and intentionally conservative.
// Thresholds: > 2% dark → Degraded; > 5% dark → Critical
const HEALTH_THRESHOLDS = {
  critical: 0.05,
  degraded: 0.02,
} as const

function getHealthLabel(ratio: number): { label: string; color: string; ring: string } {
  if (ratio >= HEALTH_THRESHOLDS.critical) {
    return { label: 'Critical', color: 'text-red-600', ring: 'stroke-red-500' }
  }
  if (ratio >= HEALTH_THRESHOLDS.degraded) {
    return { label: 'Degraded', color: 'text-amber-600', ring: 'stroke-amber-500' }
  }
  return { label: 'Healthy', color: 'text-emerald-600', ring: 'stroke-emerald-500' }
}

function HealthRing({ pct, ring, label, textColor }: {
  pct: number
  ring: string
  label: string
  textColor: string
}) {
  const r = 20
  const circ = 2 * Math.PI * r
  // pct is the "healthy" fraction — fill shows how much is up
  const dash = circ * pct
  return (
    <div className="relative flex items-center gap-2">
      <svg width="48" height="48" viewBox="0 0 48 48">
        {/* Track */}
        <circle cx="24" cy="24" r={r} fill="none" stroke="#E2E5EA" strokeWidth="4" />
        {/* Fill */}
        <circle
          cx="24" cy="24" r={r} fill="none"
          className={ring}
          strokeWidth="4"
          strokeDasharray={`${dash} ${circ}`}
          strokeLinecap="round"
          transform="rotate(-90 24 24)"
          style={{ transition: 'stroke-dasharray 0.6s ease' }}
        />
        <text
          x="24" y="28"
          textAnchor="middle"
          fontSize="10"
          fontWeight="700"
          fill="currentColor"
          className={textColor}
        >
          {Math.round(pct * 100)}%
        </text>
      </svg>
      <div>
        <p className="text-[10px] text-grid-text-dim uppercase tracking-wide leading-tight">Network Health</p>
        <p className={`text-sm font-bold leading-tight ${textColor}`}>{label}</p>
        <p className="text-[9px] text-grid-text-dim leading-tight">proxy metric</p>
      </div>
    </div>
  )
}

function Pill({ label, value, valueClass }: { label: string; value: React.ReactNode; valueClass?: string }) {
  return (
    <div className="flex flex-col items-center justify-center px-4 border-r border-grid-border last:border-r-0">
      <span className={`text-lg font-bold leading-tight ${valueClass ?? 'text-grid-text'}`}>{value}</span>
      <span className="text-[11px] text-grid-text-dim uppercase tracking-wide">{label}</span>
    </div>
  )
}

export default function TopBar() {
  const [lastUpdated, setLastUpdated] = useState(new Date())

  const { data: stats, dataUpdatedAt } = useQuery<Stats>({
    queryKey: ['stats'],
    queryFn: fetchStats,
    refetchInterval: 30_000,
  })

  useEffect(() => {
    if (dataUpdatedAt) setLastUpdated(new Date(dataUpdatedAt))
  }, [dataUpdatedAt])

  const totalPoles = stats?.total_poles ?? 0
  // Proxy: treat open_incidents as a lower bound on dark/affected poles
  const proxyDark = stats?.open_incidents ?? 0
  const healthyFraction = totalPoles > 0 ? Math.max(0, (totalPoles - proxyDark) / totalPoles) : 1
  const health = getHealthLabel(proxyDark / Math.max(totalPoles, 1))

  const formattedTime = lastUpdated.toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })

  return (
    <header className="flex items-center border-b border-grid-border bg-grid-surface px-6 card-shadow" style={{ height: '60px', minHeight: '60px' }}>
      {/* Health ring */}
      <div className="flex-shrink-0 pr-4 border-r border-grid-border mr-4">
        <HealthRing
          pct={healthyFraction}
          ring={health.ring}
          label={health.label}
          textColor={health.color}
        />
      </div>

      {/* Stat pills */}
      <div className="flex flex-1 items-center divide-x divide-grid-border overflow-x-auto">
        <Pill label="Total Poles" value={totalPoles.toLocaleString()} />
        <Pill
          label="Open Incidents"
          value={stats?.open_incidents ?? 0}
          valueClass={(stats?.open_incidents ?? 0) > 0 ? 'text-red-600' : 'text-grid-text'}
        />
        <Pill label="Total Incidents" value={stats?.total_incidents ?? 0} />
        <Pill label="Verified" value={stats?.verified_incidents ?? 0} valueClass="text-emerald-600" />
        <Pill label="Transformers" value={stats?.total_transformers ?? 0} />
        <Pill label="Device Coverage" value={`${stats?.device_coverage_percentage ?? 0}%`} valueClass="text-grid-accent" />
      </div>

      {/* Live indicator */}
      <div className="flex-shrink-0 flex items-center gap-2 pl-4 border-l border-grid-border">
        <span className="relative flex h-2 w-2">
          <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
          <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" />
        </span>
        <div className="text-right">
          <p className="text-[10px] text-grid-text-dim uppercase tracking-wide leading-tight">Live · 30s</p>
          <p className="text-[11px] font-mono text-grid-text-muted leading-tight">{formattedTime}</p>
        </div>
      </div>
    </header>
  )
}
