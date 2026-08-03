import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { fetchIncidents, updateIncidentStatus, type Incident } from '../api/incidents'
import StatusBadge from '../components/StatusBadge'
import { getConfidenceTier } from '../utils/confidence'

// ==================================================================
// Constants
// ==================================================================

const FAULT_TYPES = ['ALL', 'SPAN_FAULT', 'DEVICE_FAILURE', 'DT_FAULT', 'FEEDER_FAULT']

// Tabs matching actual TicketStatus enum values + VERIFIED from VerificationStatus
type TabKey = 'ALL' | 'OPEN' | 'ACKNOWLEDGED' | 'CREW_ASSIGNED' | 'IN_PROGRESS' | 'RESOLVED'

const STATUS_TABS: { key: TabKey; label: string }[] = [
  { key: 'ALL', label: 'All' },
  { key: 'OPEN', label: 'Open' },
  { key: 'ACKNOWLEDGED', label: 'Acknowledged' },
  { key: 'CREW_ASSIGNED', label: 'Crew Assigned' },
  { key: 'IN_PROGRESS', label: 'In Progress' },
  { key: 'RESOLVED', label: 'Resolved' },
]

// Priority badge styles for structured AI fields
const PRIORITY_STYLES: Record<string, string> = {
  LOW:      'bg-slate-100 text-slate-600 border border-slate-200',
  MEDIUM:   'bg-amber-100 text-amber-700 border border-amber-200',
  HIGH:     'bg-orange-100 text-orange-700 border border-orange-200',
  CRITICAL: 'bg-red-100 text-red-700 border border-red-200',
}

// ==================================================================
// AI Summary Card — handles both structured and flat string
// ==================================================================

function AiSummaryCard({ incident }: { incident: Incident }) {
  const [expanded, setExpanded] = useState(false)

  const hasStructured =
    incident.executive_summary ||
    incident.probable_root_cause ||
    incident.customer_impact ||
    incident.recommended_action

  if (hasStructured) {
    return (
      <div className="space-y-0.5">
        <button
          onClick={() => setExpanded((v) => !v)}
          className="text-xs font-semibold text-grid-accent hover:underline"
        >
          🤖 AI Incident Analysis {expanded ? '▲' : '▼'}
        </button>
        {expanded && (
          <div className="mt-2 rounded-lg border border-grid-border bg-grid-surface-alt p-3 space-y-2 text-xs">
            {incident.priority && (
              <div className="flex items-center gap-2">
                <span className="text-grid-text-muted font-medium">Priority:</span>
                <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-semibold ${PRIORITY_STYLES[incident.priority] ?? PRIORITY_STYLES.LOW}`}>
                  {incident.priority}
                </span>
              </div>
            )}
            {incident.executive_summary && (
              <div>
                <p className="font-semibold text-grid-text-muted mb-0.5">Executive Summary</p>
                <p className="text-grid-text">{incident.executive_summary}</p>
              </div>
            )}
            {incident.probable_root_cause && (
              <div>
                <p className="font-semibold text-grid-text-muted mb-0.5">Probable Root Cause</p>
                <p className="text-grid-text">{incident.probable_root_cause}</p>
              </div>
            )}
            {incident.customer_impact && (
              <div>
                <p className="font-semibold text-grid-text-muted mb-0.5">Customer Impact</p>
                <p className="text-grid-text">{incident.customer_impact}</p>
              </div>
            )}
            {incident.recommended_action && (
              <div>
                <p className="font-semibold text-grid-text-muted mb-0.5">Recommended Action</p>
                <p className="text-grid-text">{incident.recommended_action}</p>
              </div>
            )}
          </div>
        )}
      </div>
    )
  }

  // Flat summary fallback
  if (!incident.summary) return <span className="text-grid-text-dim text-xs">—</span>

  return (
    <div className="space-y-0.5">
      <p className="text-[10px] font-semibold text-grid-text-dim uppercase tracking-wide">🤖 AI Incident Analysis</p>
      <p className="text-xs text-grid-text-muted leading-relaxed">{incident.summary}</p>
    </div>
  )
}

// ==================================================================
// Incidents Page
// ==================================================================

export default function Incidents() {
  const [search, setSearch] = useState('')
  const [faultFilter, setFaultFilter] = useState('ALL')
  const [activeTab, setActiveTab] = useState<TabKey>('ALL')

  const queryClient = useQueryClient()

  const { data: incidents = [], isLoading } = useQuery({
    queryKey: ['incidents'],
    queryFn: fetchIncidents,
  })

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) =>
      updateIncidentStatus(id, status),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['incidents'] }),
  })

  // Tab counts
  const tabCounts = STATUS_TABS.reduce<Record<TabKey, number>>((acc, tab) => {
    acc[tab.key] = tab.key === 'ALL'
      ? incidents.length
      : incidents.filter((i: Incident) => i.status === tab.key).length
    return acc
  }, {} as Record<TabKey, number>)

  const filtered = incidents.filter((inc: Incident) => {
    if (activeTab !== 'ALL' && inc.status !== activeTab) return false
    if (faultFilter !== 'ALL' && inc.fault_type !== faultFilter) return false
    if (search) {
      const q = search.toLowerCase()
      return (
        inc.ticket_number.toLowerCase().includes(q) ||
        inc.fault_type.toLowerCase().includes(q) ||
        inc.summary.toLowerCase().includes(q) ||
        String(inc.upstream_pole_id).includes(q) ||
        String(inc.downstream_pole_id).includes(q)
      )
    }
    return true
  })

  return (
    <div className="space-y-5">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-grid-text">Incidents</h1>
        <p className="mt-1 text-sm text-grid-text-muted">
          All fault detection tickets, lifecycle status, and AI analysis
        </p>
      </div>

      {/* Status tabs */}
      <div className="flex items-center gap-1 border-b border-grid-border overflow-x-auto">
        {STATUS_TABS.map((tab) => {
          const isActive = activeTab === tab.key
          return (
            <button
              key={tab.key}
              id={`tab-${tab.key.toLowerCase()}`}
              onClick={() => setActiveTab(tab.key)}
              className={`flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap transition-colors ${
                isActive
                  ? 'border-grid-accent text-grid-accent'
                  : 'border-transparent text-grid-text-muted hover:text-grid-text hover:border-grid-border'
              }`}
            >
              {tab.label}
              <span className={`inline-flex items-center justify-center rounded-full px-1.5 py-0.5 text-[10px] font-bold min-w-[18px] ${
                isActive ? 'bg-blue-100 text-blue-700' : 'bg-slate-100 text-slate-500'
              }`}>
                {tabCounts[tab.key]}
              </span>
            </button>
          )
        })}
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-3">
        <input
          id="incident-search"
          type="text"
          placeholder="Search tickets…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="rounded-lg border border-grid-border bg-grid-surface px-4 py-2 text-sm text-grid-text placeholder-grid-text-dim focus:border-grid-accent focus:outline-none w-64 card-shadow"
        />
        <select
          id="fault-type-filter"
          value={faultFilter}
          onChange={(e) => setFaultFilter(e.target.value)}
          className="rounded-lg border border-grid-border bg-grid-surface px-4 py-2 text-sm text-grid-text focus:border-grid-accent focus:outline-none card-shadow"
        >
          {FAULT_TYPES.map((f) => (
            <option key={f} value={f}>
              {f === 'ALL' ? 'All Fault Types' : f.replace(/_/g, ' ')}
            </option>
          ))}
        </select>
      </div>

      {/* Table */}
      <div className="rounded-xl border border-grid-border bg-grid-surface overflow-x-auto card-shadow">
        {isLoading ? (
          <div className="p-8 text-center text-grid-text-muted">Loading incidents…</div>
        ) : filtered.length === 0 ? (
          <div className="p-8 text-center text-grid-text-muted">No incidents match your filters.</div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-grid-border text-left bg-grid-surface-alt">
                <th className="px-4 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Ticket</th>
                <th className="px-4 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Fault Type</th>
                <th className="px-4 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Topology</th>
                <th className="px-4 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Upstream → Downstream</th>
                <th className="px-4 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Confidence</th>
                <th className="px-4 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Status</th>
                <th className="px-4 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Verification</th>
                <th className="px-4 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Detected</th>
                <th className="px-4 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide min-w-[260px]">🤖 AI Incident Analysis</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((inc: Incident) => {
                const confidence = getConfidenceTier(inc.confidence)
                return (
                  <tr
                    key={inc.id}
                    className="border-b border-grid-border/60 hover:bg-grid-surface-alt transition-colors"
                  >
                    {/* Ticket number */}
                    <td className="px-4 py-3">
                      <span className="font-mono text-xs text-grid-text font-semibold">{inc.ticket_number}</span>
                      {inc.households_affected !== undefined && (
                        <p className="text-[10px] text-grid-text-dim mt-0.5">~{inc.households_affected} households</p>
                      )}
                    </td>

                    {/* Fault type */}
                    <td className="px-4 py-3">
                      <StatusBadge value={inc.fault_type} />
                    </td>

                    {/* Topology source */}
                    <td className="px-4 py-3">
                      {inc.topology_source ? (
                        <StatusBadge value={inc.topology_source} />
                      ) : (
                        <span className="text-grid-text-dim text-xs">—</span>
                      )}
                    </td>

                    {/* Pole boundary */}
                    <td className="px-4 py-3 text-xs text-grid-text font-mono">
                      #{inc.upstream_pole_id} → #{inc.downstream_pole_id}
                    </td>

                    {/* Confidence tier badge */}
                    <td className="px-4 py-3">
                      <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold ${confidence.badgeClass}`}>
                        {confidence.label}
                        <span className="opacity-70">· {confidence.pct}</span>
                      </span>
                    </td>

                    {/* Status + quick transitions */}
                    <td className="px-4 py-3">
                      <div className="flex flex-col gap-1">
                        <StatusBadge value={inc.status} />
                        {(inc.status === 'OPEN' || inc.status === 'ACKNOWLEDGED') && (
                          <select
                            className="mt-1 text-[10px] rounded border border-grid-border bg-grid-surface px-1 py-0.5 text-grid-text-muted cursor-pointer"
                            value=""
                            onChange={(e) => {
                              if (e.target.value) {
                                statusMutation.mutate({ id: inc.id, status: e.target.value })
                              }
                            }}
                          >
                            <option value="">Move to…</option>
                            {inc.status === 'OPEN' && <option value="ACKNOWLEDGED">Acknowledged</option>}
                            {(inc.status === 'OPEN' || inc.status === 'ACKNOWLEDGED') && (
                              <option value="CREW_ASSIGNED">Crew Assigned</option>
                            )}
                          </select>
                        )}
                      </div>
                    </td>

                    {/* Verification */}
                    <td className="px-4 py-3">
                      <StatusBadge value={inc.verification_status} />
                    </td>

                    {/* Detected at */}
                    <td className="px-4 py-3 text-xs text-grid-text-muted whitespace-nowrap">
                      {new Date(inc.detected_at).toLocaleString()}
                    </td>

                    {/* AI Summary card */}
                    <td className="px-4 py-3 max-w-xs">
                      <AiSummaryCard incident={inc} />
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
