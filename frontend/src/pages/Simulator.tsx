import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  simulateSpanFault,
  simulateDeviceFailure,
  simulateRestore,
  simulateDuplicateTelemetry,
  simulateOutOfOrderTelemetry,
  simulateDtFault,
  simulateFeederFault,
  type SimulatorResponse,
  type DuplicateTelemetryResponse,
  type OutOfOrderTelemetryResponse,
} from '../api/simulator'
import { seedNetwork, resetNetwork } from '../api/network'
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
  title, description,
}: {
  title: string
  description: string
}) {
  return (
    <div className="rounded-xl border border-dashed border-grid-border bg-grid-surface-alt flex flex-col h-full">
      <div className="rounded-t-xl border-b border-dashed border-grid-border px-5 py-4 border-l-4 border-l-slate-300">
        <div className="flex items-center gap-2">
          <h3 className="text-sm font-bold text-grid-text-muted">{title}</h3>
        </div>
        <p className="mt-0.5 text-xs text-grid-text-dim">{description}</p>
      </div>
      <div className="p-5 flex flex-col gap-3 flex-1 justify-end">
        <button
          disabled
          className="w-full rounded-lg px-4 py-2 text-sm font-semibold text-slate-500 bg-slate-100/50 border border-slate-200 cursor-not-allowed"
          title={`${title} isn't available yet`}
        >
          Not yet available
        </button>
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
// New UI Components
// ==================================================================

function NetworkCard({
  onActivity,
}: {
  onActivity: (entry: ActivityEntry) => void
}) {
  const [loadingSeed, setLoadingSeed] = useState(false)
  const [loadingReset, setLoadingReset] = useState(false)
  const queryClient = useQueryClient()

  async function handleSeed() {
    setLoadingSeed(true)
    try {
      const res = await seedNetwork()
      queryClient.invalidateQueries()
      onActivity({
        id: ++activityCounter,
        ts: new Date().toLocaleTimeString(),
        label: 'Network: Seed',
        outcome: res.message,
        ok: true,
      })
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed'
      onActivity({
        id: ++activityCounter,
        ts: new Date().toLocaleTimeString(),
        label: 'Network: Seed',
        outcome: `Error: ${msg}`,
        ok: false,
      })
    } finally {
      setLoadingSeed(false)
    }
  }

  async function handleReset() {
    if (!window.confirm("Are you sure you want to completely wipe and reseed the network? This is destructive.")) return
    setLoadingReset(true)
    try {
      const res = await resetNetwork()
      queryClient.invalidateQueries()
      onActivity({
        id: ++activityCounter,
        ts: new Date().toLocaleTimeString(),
        label: 'Network: Reset',
        outcome: res.message,
        ok: true,
      })
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed'
      onActivity({
        id: ++activityCounter,
        ts: new Date().toLocaleTimeString(),
        label: 'Network: Reset',
        outcome: `Error: ${msg}`,
        ok: false,
      })
    } finally {
      setLoadingReset(false)
    }
  }

  return (
    <div className="rounded-xl border border-grid-border bg-grid-surface card-shadow">
      <div className="rounded-t-xl border-b border-grid-border px-5 py-4 border-l-4 border-l-indigo-500">
        <h3 className="text-sm font-bold text-grid-text">Network</h3>
        <p className="mt-0.5 text-xs text-grid-text-muted">Seed or regenerate the synthetic pole/transformer registry.</p>
      </div>
      <div className="p-5 space-y-3">
        <div className="flex gap-3">
          <button
            type="button"
            onClick={handleSeed}
            disabled={loadingSeed || loadingReset}
            className="flex-1 rounded-lg px-2 py-2 text-xs font-semibold bg-indigo-600 text-white hover:bg-indigo-700 transition-colors disabled:opacity-40"
          >
            {loadingSeed ? 'Seeding…' : 'Ensure network exists'}
          </button>
          <button
            type="button"
            onClick={handleReset}
            disabled={loadingSeed || loadingReset}
            className="flex-1 rounded-lg px-2 py-2 text-xs font-semibold border border-red-500 text-red-600 hover:bg-red-50 transition-colors disabled:opacity-40"
          >
            {loadingReset ? 'Resetting…' : 'Reset network (destructive)'}
          </button>
        </div>
      </div>
    </div>
  )
}

function DuplicateTelemetryCard({
  onActivity,
}: {
  onActivity: (entry: ActivityEntry) => void
}) {
  const [poleId, setPoleId] = useState('')
  const [repeatCount, setRepeatCount] = useState(5)
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<DuplicateTelemetryResponse | null>(null)
  const [error, setError] = useState('')
  const queryClient = useQueryClient()

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!poleId.trim()) return
    setLoading(true)
    setError('')
    setResult(null)
    try {
      const res = await simulateDuplicateTelemetry(poleId.trim(), repeatCount)
      setResult(res)
      queryClient.invalidateQueries({ queryKey: ['stats'] })
      queryClient.invalidateQueries({ queryKey: ['incidents'] })
      queryClient.invalidateQueries({ queryKey: ['telemetry'] })
      
      const ok = res.accepted_count === 1 && res.rejected_count === res.repeat_count - 1
      onActivity({
        id: ++activityCounter,
        ts: new Date().toLocaleTimeString(),
        label: `Noise Duplicate: ${poleId.trim()}`,
        outcome: `${res.repeat_count} sent → ${res.accepted_count} applied, ${res.rejected_count} rejected`,
        ok,
      })
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed'
      setError(msg)
      onActivity({
        id: ++activityCounter,
        ts: new Date().toLocaleTimeString(),
        label: `Noise Duplicate: ${poleId.trim()}`,
        outcome: `Error: ${msg}`,
        ok: false,
      })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="rounded-xl border border-grid-border bg-grid-surface card-shadow">
      <div className="rounded-t-xl border-b border-grid-border px-5 py-4 border-l-4 border-l-purple-500">
        <h3 className="text-sm font-bold text-grid-text">Noise: duplicate telemetry</h3>
        <p className="mt-0.5 text-xs text-grid-text-muted">Same packet resent several times — must apply exactly one state change.</p>
      </div>
      <div className="p-5 space-y-3">
        <form onSubmit={handleSubmit} className="flex gap-3 items-end">
          <div className="flex-1">
            <label className="block text-xs font-medium text-grid-text-muted mb-1">Pole ID</label>
            <input
              type="text"
              placeholder="e.g. P-000042"
              value={poleId}
              onChange={(e) => setPoleId(e.target.value)}
              className="w-full rounded-lg border border-grid-border bg-grid-bg px-3 py-2 text-sm text-grid-text placeholder-grid-text-dim focus:border-grid-accent focus:outline-none"
            />
          </div>
          <div className="w-16">
            <label className="block text-xs font-medium text-grid-text-muted mb-1">Repeat</label>
            <input
              type="number"
              min="1"
              value={repeatCount}
              onChange={(e) => setRepeatCount(parseInt(e.target.value) || 1)}
              className="w-full rounded-lg border border-grid-border bg-grid-bg px-3 py-2 text-sm text-grid-text focus:border-grid-accent focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={loading || !poleId.trim()}
            className="rounded-lg px-4 py-2 text-sm font-semibold text-white bg-purple-600 hover:bg-purple-700 transition-colors disabled:opacity-40"
          >
            {loading ? '...' : 'Send'}
          </button>
        </form>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">
            {error}
          </div>
        )}

        {result && (
          <div className={`rounded-lg border px-3 py-2 text-xs space-y-1 ${
            (result.accepted_count === 1 && result.rejected_count === result.repeat_count - 1)
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-amber-200 bg-amber-50 text-amber-800'
          }`}>
            <p className="font-semibold">
              {result.repeat_count} sent → {result.accepted_count} applied, {result.rejected_count} rejected as duplicate {(result.accepted_count === 1 && result.rejected_count === result.repeat_count - 1) ? '✓' : '✕'}
            </p>
          </div>
        )}
      </div>
    </div>
  )
}

function OutOfOrderTelemetryCard({
  onActivity,
}: {
  onActivity: (entry: ActivityEntry) => void
}) {
  const [poleId, setPoleId] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<OutOfOrderTelemetryResponse | null>(null)
  const [error, setError] = useState('')
  const queryClient = useQueryClient()

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!poleId.trim()) return
    setLoading(true)
    setError('')
    setResult(null)
    try {
      const res = await simulateOutOfOrderTelemetry(poleId.trim())
      setResult(res)
      queryClient.invalidateQueries({ queryKey: ['stats'] })
      queryClient.invalidateQueries({ queryKey: ['incidents'] })
      queryClient.invalidateQueries({ queryKey: ['telemetry'] })
      
      const ok = res.rejected_stale_restore && !res.final_energized_state
      onActivity({
        id: ++activityCounter,
        ts: new Date().toLocaleTimeString(),
        label: `Noise Out-Of-Order: ${poleId.trim()}`,
        outcome: ok ? 'Stale restore correctly blocked' : 'Failed to block stale restore',
        ok,
      })
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed'
      setError(msg)
      onActivity({
        id: ++activityCounter,
        ts: new Date().toLocaleTimeString(),
        label: `Noise Out-Of-Order: ${poleId.trim()}`,
        outcome: `Error: ${msg}`,
        ok: false,
      })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="rounded-xl border border-grid-border bg-grid-surface card-shadow">
      <div className="rounded-t-xl border-b border-grid-border px-5 py-4 border-l-4 border-l-orange-500">
        <h3 className="text-sm font-bold text-grid-text">Noise: out-of-order telemetry</h3>
        <p className="mt-0.5 text-xs text-grid-text-muted">A stale 'restored' packet arrives after a newer 'lost' packet — must not win.</p>
      </div>
      <div className="p-5 space-y-3">
        <form onSubmit={handleSubmit} className="flex gap-3 items-end">
          <div className="flex-1">
            <label className="block text-xs font-medium text-grid-text-muted mb-1">Pole ID</label>
            <input
              type="text"
              placeholder="e.g. P-000042"
              value={poleId}
              onChange={(e) => setPoleId(e.target.value)}
              className="w-full rounded-lg border border-grid-border bg-grid-bg px-3 py-2 text-sm text-grid-text placeholder-grid-text-dim focus:border-grid-accent focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={loading || !poleId.trim()}
            className="rounded-lg px-4 py-2 text-sm font-semibold text-white bg-orange-600 hover:bg-orange-700 transition-colors disabled:opacity-40"
          >
            {loading ? '...' : 'Send'}
          </button>
        </form>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">
            {error}
          </div>
        )}

        {result && (
          <div className={`rounded-lg border px-3 py-2 text-xs space-y-1 ${
            (result.rejected_stale_restore && !result.final_energized_state)
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-red-200 bg-red-50 text-red-800'
          }`}>
            <p className="font-semibold">
              {(result.rejected_stale_restore && !result.final_energized_state)
                ? 'Pole still dark after stale restore ✓ (correct)'
                : 'Stale restore incorrectly won! ✕'}
            </p>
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

      {/* Section 1: Active fault injection & Tools */}
      <div>
        <SectionHeader
          title="⚡ Fault Injection & Tools"
          subtitle="These scenarios are fully wired to backend endpoints and will trigger the localization pipeline."
        />
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          <NetworkCard onActivity={addActivity} />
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
          <FaultCard
            id="sim-dt-fault"
            title="Transformer Fault (DT Fault)"
            description="Entire DT goes dark at once. Enter the transformer DT ID (e.g. D-0001). All poles are darkened simultaneously and localization returns DT_FAULT."
            label="Transformer DT ID"
            placeholder="e.g. D-0001"
            accentClass="border-l-rose-600"
            btnClass="bg-rose-600 hover:bg-rose-700"
            onSubmit={simulateDtFault}
            onActivity={addActivity}
          />
          <FaultCard
            id="sim-feeder-fault"
            title="Feeder Fault"
            description="Every transformer on a feeder goes dark simultaneously. Enter the feeder ID (e.g. F-001). Produces a single FEEDER_FAULT ticket — not one per transformer."
            label="Feeder ID"
            placeholder="e.g. F-001"
            accentClass="border-l-orange-600"
            btnClass="bg-orange-600 hover:bg-orange-700"
            onSubmit={simulateFeederFault}
            onActivity={addActivity}
          />
          <ComingSoonCard
            title="Storm Mode — Multi-Fault"
            description="Inject 3 simultaneous span faults across different transformers/branches. Should produce exactly one ticket per fault, not merged or inflated."
          />
          <DuplicateTelemetryCard onActivity={addActivity} />
          <OutOfOrderTelemetryCard onActivity={addActivity} />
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

      {/* Section 3: Scheduled outage — backend pending */}
      <div>
        <SectionHeader
          title="📅 Scheduled Outage"
          subtitle="Declare a planned maintenance window. Backend pending — GET /scheduled-outages exists, POST does not yet."
        />
        <ComingSoonCard
          title="Declare Scheduled Outage"
          description="Form to register a planned maintenance/load-shedding window. Faults during this window will be suppressed (no ticket created)."
        />
      </div>

      {/* Activity log — always visible at bottom */}
      <ActivityLog entries={log} />
    </div>
  )
}
