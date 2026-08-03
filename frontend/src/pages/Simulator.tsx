import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  simulateSpanFault,
  simulateDeviceFailure,
  simulateRestore,
  type SimulatorResponse,
} from '../api/simulator'
import { fetchIncidents, type Incident } from '../api/incidents'

// ==================================================================
// Types
// ==================================================================

interface ActivityEntry {
  id: number
  ts: string
  label: string
  outcome: string
  ok: boolean
}

let activityCounter = 0

// ==================================================================
// Section header
// ==================================================================

function SectionHeader({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <div className="mb-4">
      <h2 className="text-base font-bold text-grid-text">{title}</h2>
      <p className="text-xs text-grid-text-muted mt-0.5">{subtitle}</p>
    </div>
  )
}

// ==================================================================
// Fault injection card (wired)
// ==================================================================

interface FaultCardProps {
  id: string
  title: string
  description: string
  label: string
  placeholder: string
  accentClass: string
  btnClass: string
  onSubmit: (value: string) => Promise<SimulatorResponse>
  onActivity: (entry: ActivityEntry) => void
}

function FaultCard({
  id, title, description, label, placeholder,
  accentClass, btnClass, onSubmit, onActivity,
}: FaultCardProps) {
  const [value, setValue] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<SimulatorResponse | null>(null)
  const [error, setError] = useState('')
  const queryClient = useQueryClient()

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!value.trim()) return
    setLoading(true)
    setError('')
    setResult(null)
    try {
      const res = await onSubmit(value.trim())
      setResult(res)
      queryClient.invalidateQueries({ queryKey: ['stats'] })
      queryClient.invalidateQueries({ queryKey: ['incidents'] })
      queryClient.invalidateQueries({ queryKey: ['telemetry'] })

      const outcome = res.faults_detected !== undefined
        ? `${res.faults_detected} fault(s) · ${res.tickets_created} ticket(s)`
        : res.message
      onActivity({
        id: ++activityCounter,
        ts: new Date().toLocaleTimeString(),
        label: `${title}: ${value.trim()}`,
        outcome,
        ok: res.validated !== false,
      })
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Request failed'
      setError(msg)
      onActivity({
        id: ++activityCounter,
        ts: new Date().toLocaleTimeString(),
        label: `${title}: ${value.trim()}`,
        outcome: `Error: ${msg}`,
        ok: false,
      })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="rounded-xl border border-grid-border bg-grid-surface card-shadow">
      {/* Card header with accent left border */}
      <div className={`rounded-t-xl border-b border-grid-border px-5 py-4 border-l-4 ${accentClass}`}>
        <h3 className="text-sm font-bold text-grid-text">{title}</h3>
        <p className="mt-0.5 text-xs text-grid-text-muted">{description}</p>
      </div>
      <div className="p-5 space-y-3">
        <form onSubmit={handleSubmit} className="flex gap-3">
          <div className="flex-1">
            <label htmlFor={id} className="block text-xs font-medium text-grid-text-muted mb-1">
              {label}
            </label>
            <input
              id={id}
              type="text"
              placeholder={placeholder}
              value={value}
              onChange={(e) => setValue(e.target.value)}
              className="w-full rounded-lg border border-grid-border bg-grid-bg px-3 py-2 text-sm text-grid-text placeholder-grid-text-dim focus:border-grid-accent focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={loading || !value.trim()}
            className={`self-end rounded-lg px-4 py-2 text-sm font-semibold text-white transition-colors disabled:opacity-40 ${btnClass}`}
          >
            {loading ? 'Running…' : 'Execute'}
          </button>
        </form>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {result && (
          <div className={`rounded-lg border px-4 py-3 text-sm space-y-1 ${
            result.validated
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : result.validated === false
              ? 'border-amber-200 bg-amber-50 text-amber-800'
              : 'border-blue-200 bg-blue-50 text-blue-800'
          }`}>
            <p className="font-semibold">{result.message}</p>
            {result.faults_detected !== undefined && (
              <p className="text-xs opacity-80">
                Faults: {result.faults_detected} · Tickets: {result.tickets_created}
              </p>
            )}
            {result.verified_tickets !== undefined && (
              <p className="text-xs opacity-80">Verified tickets: {result.verified_tickets}</p>
            )}
            {result.faults && result.faults.length > 0 && (
              <ul className="text-xs space-y-0.5 mt-1">
                {result.faults.map((f, i) => (
                  <li key={i}>
                    {f.fault_type}: {f.upstream_pole} → {f.downstream_pole} ({(f.confidence * 100).toFixed(0)}%)
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

// ==================================================================
// Coming Soon card (backend endpoint not yet implemented)
// ==================================================================

function ComingSoonCard({
  title, description, expectedEndpoint, expectedShape,
}: {
  title: string
  description: string
  expectedEndpoint: string
  expectedShape: string
}) {
  return (
    <div className="rounded-xl border border-dashed border-grid-border bg-grid-surface-alt">
      <div className="rounded-t-xl border-b border-dashed border-grid-border px-5 py-4 border-l-4 border-l-slate-300">
        <div className="flex items-center gap-2">
          <h3 className="text-sm font-bold text-grid-text-muted">{title}</h3>
          <span className="inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-bold bg-slate-100 text-slate-500 border border-slate-200">
            BACKEND PENDING
          </span>
        </div>
        <p className="mt-0.5 text-xs text-grid-text-dim">{description}</p>
      </div>
      <div className="p-5 space-y-2">
        <p className="text-xs font-medium text-grid-text-muted">Expected endpoint:</p>
        <code className="block text-xs font-mono text-grid-accent bg-grid-bg rounded px-3 py-2 border border-grid-border">
          {expectedEndpoint}
        </code>
        <code className="block text-xs font-mono text-grid-text-dim bg-grid-bg rounded px-3 py-2 border border-grid-border whitespace-pre">
          {expectedShape}
        </code>
      </div>
    </div>
  )
}

// ==================================================================
// Repair section — one-click restore per open incident
// ==================================================================

function RepairSection({
  onActivity,
}: {
  onActivity: (entry: ActivityEntry) => void
}) {
  const queryClient = useQueryClient()
  const { data: incidents = [], isLoading } = useQuery({
    queryKey: ['incidents'],
    queryFn: fetchIncidents,
  })

  const openIncidents = incidents.filter(
    (i: Incident) => i.status === 'OPEN' || i.status === 'ACKNOWLEDGED' || i.status === 'CREW_ASSIGNED'
  )

  const [repairing, setRepairing] = useState<Record<number, boolean>>({})

  async function handleRepair(inc: Incident) {
    setRepairing((p) => ({ ...p, [inc.id]: true }))
    try {
      const res = await simulateRestore(String(inc.downstream_pole_id))
      queryClient.invalidateQueries({ queryKey: ['stats'] })
      queryClient.invalidateQueries({ queryKey: ['incidents'] })
      onActivity({
        id: ++activityCounter,
        ts: new Date().toLocaleTimeString(),
        label: `Repair: ${inc.ticket_number} → pole #${inc.downstream_pole_id}`,
        outcome: `${res.verified_tickets ?? 0} ticket(s) verified`,
        ok: true,
      })
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed'
      onActivity({
        id: ++activityCounter,
        ts: new Date().toLocaleTimeString(),
        label: `Repair: ${inc.ticket_number}`,
        outcome: `Error: ${msg}`,
        ok: false,
      })
    } finally {
      setRepairing((p) => ({ ...p, [inc.id]: false }))
    }
  }

  return (
    <div className="rounded-xl border border-grid-border bg-grid-surface card-shadow">
      <div className="border-b border-grid-border px-5 py-4">
        <h3 className="text-sm font-bold text-grid-text">🔧 Repair — Restore Power</h3>
        <p className="text-xs text-grid-text-muted mt-0.5">
          One-click restore for any open incident. Fires the restore flow for the downstream pole.
        </p>
      </div>
      <div className="p-5">
        {isLoading ? (
          <p className="text-sm text-grid-text-muted">Loading incidents…</p>
        ) : openIncidents.length === 0 ? (
          <p className="text-sm text-grid-text-muted">No open incidents to repair.</p>
        ) : (
          <div className="space-y-2">
            {openIncidents.map((inc: Incident) => (
              <div
                key={inc.id}
                className="flex items-center justify-between gap-4 rounded-lg border border-grid-border bg-grid-surface-alt px-4 py-3"
              >
                <div className="min-w-0">
                  <p className="text-xs font-mono font-semibold text-grid-text truncate">{inc.ticket_number}</p>
                  <p className="text-[10px] text-grid-text-muted mt-0.5">
                    {inc.fault_type.replace(/_/g, ' ')} · Pole #{inc.downstream_pole_id}
                  </p>
                </div>
                <button
                  disabled={repairing[inc.id]}
                  onClick={() => handleRepair(inc)}
                  className="flex-shrink-0 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-40 transition-colors"
                >
                  {repairing[inc.id] ? 'Restoring…' : 'Restore'}
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

// ==================================================================
// Activity Log
// ==================================================================

function ActivityLog({ entries }: { entries: ActivityEntry[] }) {
  return (
    <div className="rounded-xl border border-grid-border bg-grid-surface card-shadow">
      <div className="border-b border-grid-border px-5 py-4 flex items-center justify-between">
        <div>
          <h3 className="text-sm font-bold text-grid-text">📋 Activity Log</h3>
          <p className="text-xs text-grid-text-muted mt-0.5">Running feed of simulator actions and outcomes this session</p>
        </div>
        {entries.length > 0 && (
          <span className="text-xs text-grid-text-dim">{entries.length} event{entries.length !== 1 ? 's' : ''}</span>
        )}
      </div>
      <div className="p-5">
        {entries.length === 0 ? (
          <p className="text-sm text-grid-text-muted text-center py-4">
            No activity yet. Execute a fault injection above to see results here.
          </p>
        ) : (
          <div className="space-y-2 max-h-64 overflow-y-auto">
            {[...entries].reverse().map((entry) => (
              <div
                key={entry.id}
                className={`flex items-start gap-3 rounded-lg px-3 py-2.5 text-xs border ${
                  entry.ok
                    ? 'border-emerald-200 bg-emerald-50'
                    : 'border-red-200 bg-red-50'
                }`}
              >
                <span className={`mt-0.5 text-base leading-none ${entry.ok ? 'text-emerald-500' : 'text-red-500'}`}>
                  {entry.ok ? '✓' : '✕'}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="font-semibold text-grid-text truncate">{entry.label}</p>
                  <p className="text-grid-text-muted mt-0.5">{entry.outcome}</p>
                </div>
                <span className="flex-shrink-0 font-mono text-grid-text-dim">{entry.ts}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

// ==================================================================
// Main Simulator Page
// ==================================================================

export default function Simulator() {
  const [log, setLog] = useState<ActivityEntry[]>([])

  function addActivity(entry: ActivityEntry) {
    setLog((prev) => [...prev, entry])
  }

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-grid-text">Simulator</h1>
        <p className="mt-1 text-sm text-grid-text-muted">
          Inject faults and test the localization pipeline. Wired scenarios execute real backend endpoints.
        </p>
      </div>

      {/* Section 1: Active fault injection */}
      <div>
        <SectionHeader
          title="⚡ Fault Injection"
          subtitle="These scenarios are fully wired to backend endpoints and will trigger the localization pipeline."
        />
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          <FaultCard
            id="sim-span-fault"
            title="Span Fault"
            description="Simulates a power line break. Starting from the selected pole, all downstream poles lose power simultaneously. Localization should return SPAN_FAULT."
            label="Downstream Pole ID"
            placeholder="e.g. P-000042"
            accentClass="border-l-red-500"
            btnClass="bg-red-600 hover:bg-red-700"
            onSubmit={simulateSpanFault}
            onActivity={addActivity}
          />
          <FaultCard
            id="sim-device-failure"
            title="Device-Only Fault (Silent Sensor)"
            description="The pole's sensor goes dark while power stays on — downstream poles remain energized. Localization returns DEVICE_FAILURE. A ticket NOT appearing would be a bug; but only one ticket for this pole should be created."
            label="Pole ID"
            placeholder="e.g. P-000042"
            accentClass="border-l-amber-500"
            btnClass="bg-amber-600 hover:bg-amber-700"
            onSubmit={simulateDeviceFailure}
            onActivity={addActivity}
          />
        </div>
      </div>

      {/* Section 2: Coming soon */}
      <div>
        <SectionHeader
          title="🚧 Additional Fault Types — Backend Endpoints Pending"
          subtitle="These fault types are defined and the UI is ready. Wiring awaits the corresponding backend simulator endpoints."
        />
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          <ComingSoonCard
            title="Transformer Fault (DT Fault)"
            description="Entire DT goes dark at once. Root pole loses power — should produce DT_FAULT via localization."
            expectedEndpoint="POST /simulate/dt-fault"
            expectedShape={'{ "transformer_id": number }'}
          />
          <ComingSoonCard
            title="Feeder Fault"
            description="Every transformer on a feeder goes dark simultaneously. Should produce a single FEEDER_FAULT ticket."
            expectedEndpoint="POST /simulate/feeder-fault"
            expectedShape={'{ "feeder_id": string }'}
          />
          <ComingSoonCard
            title="Storm Mode — Multi-Fault"
            description="Inject 3 simultaneous span faults across different transformers/branches. Should produce exactly one ticket per fault, not merged or inflated."
            expectedEndpoint="POST /simulate/storm-mode"
            expectedShape={'{ } // backend picks poles automatically'}
          />
        </div>
      </div>

      {/* Section 3: Repair */}
      <div>
        <SectionHeader
          title="🔧 Repair"
          subtitle="Restore power to any currently open incident without manually copying a pole ID."
        />
        <RepairSection onActivity={addActivity} />
      </div>

      {/* Section 4: Scheduled outage — backend pending */}
      <div>
        <SectionHeader
          title="📅 Scheduled Outage"
          subtitle="Declare a planned maintenance window. Backend pending — GET /scheduled-outages exists, POST does not yet."
        />
        <ComingSoonCard
          title="Declare Scheduled Outage"
          description="Form to register a planned maintenance/load-shedding window. Faults during this window will be suppressed (no ticket created)."
          expectedEndpoint="POST /scheduled-outages"
          expectedShape={'{\n  "scope": "feeder" | "dt",\n  "target_id": string,\n  "start": ISO-8601,\n  "end": ISO-8601,\n  "reason": string\n}'}
        />
      </div>

      {/* Activity log — always visible at bottom */}
      <ActivityLog entries={log} />
    </div>
  )
}
