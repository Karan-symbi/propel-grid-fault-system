import { useQuery } from '@tanstack/react-query'
import { fetchStats } from '../api/stats'
import { fetchIncidents, type Incident } from '../api/incidents'
import StatCard from '../components/StatCard'
import StatusBadge from '../components/StatusBadge'
import { getConfidenceTier } from '../utils/confidence'

export default function Dashboard() {
  const { data: stats, isLoading: statsLoading } = useQuery({
    queryKey: ['stats'],
    queryFn: fetchStats,
    refetchInterval: 30_000,
  })

  const { data: incidents, isLoading: incidentsLoading } = useQuery({
    queryKey: ['incidents'],
    queryFn: fetchIncidents,
    refetchInterval: 30_000,
  })

  const recentIncidents = incidents?.slice(0, 6) ?? []

  if (statsLoading) {
    return (
      <div className="flex h-full items-center justify-center">
        <p className="text-grid-text-muted">Loading dashboard…</p>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-grid-text">Dashboard</h1>
        <p className="mt-1 text-sm text-grid-text-muted">
          Real-time overview of the grid monitoring system
        </p>
      </div>

      {/* Primary stat cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Total Poles"
          value={stats?.total_poles ?? 0}
          icon="📍"
          borderAccent="border-b-grid-accent"
        />
        <StatCard
          label="Open Incidents"
          value={stats?.open_incidents ?? 0}
          icon="🔴"
          accent="text-grid-danger"
          borderAccent="border-b-red-400"
        />
        <StatCard
          label="Verified Resolutions"
          value={stats?.verified_incidents ?? 0}
          icon="✅"
          accent="text-grid-success"
          borderAccent="border-b-emerald-400"
        />
        <StatCard
          label="Transformers"
          value={stats?.total_transformers ?? 0}
          icon="🏭"
        />
      </div>

      {/* Secondary stat cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Total Incidents"
          value={stats?.total_incidents ?? 0}
          icon="🎫"
          accent="text-grid-warning"
        />
        <StatCard
          label="Telemetry Records"
          value={stats?.telemetry_records ?? 0}
          icon="📡"
          accent="text-grid-info"
        />
        <StatCard
          label="Unknown Topology"
          value={`${stats?.unknown_topology_percentage ?? 0}%`}
          icon="🔮"
          accent="text-grid-warning"
        />
        <StatCard
          label="Device Coverage"
          value={`${stats?.device_coverage_percentage ?? 0}%`}
          icon="📶"
          accent="text-grid-success"
        />
      </div>

      {/* Recent Incidents */}
      <div className="rounded-xl border border-grid-border bg-grid-surface card-shadow">
        <div className="border-b border-grid-border px-5 py-4 bg-grid-surface-alt rounded-t-xl">
          <h2 className="text-base font-semibold text-grid-text">Recent Incidents</h2>
          <p className="text-xs text-grid-text-muted mt-0.5">Last 6 fault detection events</p>
        </div>
        {incidentsLoading ? (
          <div className="p-6 text-center text-grid-text-muted">Loading…</div>
        ) : recentIncidents.length === 0 ? (
          <div className="p-8 text-center">
            <p className="text-grid-text-muted text-sm">No incidents yet.</p>
            <p className="text-grid-text-dim text-xs mt-1">Use the Simulator to inject faults.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-grid-border text-left bg-grid-surface-alt">
                  <th className="px-5 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Ticket</th>
                  <th className="px-5 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Fault Type</th>
                  <th className="px-5 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Confidence</th>
                  <th className="px-5 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Status</th>
                  <th className="px-5 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Verification</th>
                  <th className="px-5 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Detected</th>
                </tr>
              </thead>
              <tbody>
                {recentIncidents.map((inc: Incident) => {
                  const conf = getConfidenceTier(inc.confidence)
                  return (
                    <tr
                      key={inc.id}
                      className="border-b border-grid-border/60 hover:bg-grid-surface-alt transition-colors"
                    >
                      <td className="px-5 py-3 font-mono text-xs text-grid-text font-semibold">{inc.ticket_number}</td>
                      <td className="px-5 py-3"><StatusBadge value={inc.fault_type} /></td>
                      <td className="px-5 py-3">
                        <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold ${conf.badgeClass}`}>
                          {conf.label} · {conf.pct}
                        </span>
                      </td>
                      <td className="px-5 py-3"><StatusBadge value={inc.status} /></td>
                      <td className="px-5 py-3"><StatusBadge value={inc.verification_status} /></td>
                      <td className="px-5 py-3 text-xs text-grid-text-muted whitespace-nowrap">
                        {new Date(inc.detected_at).toLocaleString()}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
