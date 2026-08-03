import { useQuery } from '@tanstack/react-query'
import { fetchLatestTelemetry, type TelemetryRecord } from '../api/telemetry'

const EVENT_STYLES: Record<string, string> = {
  power_lost:     'bg-red-100 text-red-700 border border-red-200',
  power_restored: 'bg-emerald-100 text-emerald-700 border border-emerald-200',
  heartbeat:      'bg-slate-100 text-slate-600 border border-slate-200',
  boot:           'bg-blue-100 text-blue-700 border border-blue-200',
}

export default function Telemetry() {
  const { data: records = [], isLoading } = useQuery({
    queryKey: ['telemetry'],
    queryFn: fetchLatestTelemetry,
    refetchInterval: 30_000,
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-grid-text">Telemetry</h1>
        <p className="mt-1 text-sm text-grid-text-muted">
          Latest telemetry records from grid monitoring devices
        </p>
      </div>

      <div className="rounded-xl border border-grid-border bg-grid-surface overflow-x-auto card-shadow">
        {isLoading ? (
          <div className="p-8 text-center text-grid-text-muted">Loading telemetry…</div>
        ) : records.length === 0 ? (
          <div className="p-8 text-center text-grid-text-muted">
            No telemetry recorded yet. Use the Simulator to generate events.
          </div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-grid-border text-left bg-grid-surface-alt">
                <th className="px-5 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Timestamp</th>
                <th className="px-5 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Pole</th>
                <th className="px-5 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Device</th>
                <th className="px-5 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Event</th>
                <th className="px-5 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">RSSI</th>
                <th className="px-5 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Battery</th>
                <th className="px-5 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Firmware</th>
                <th className="px-5 py-3 text-xs font-semibold text-grid-text-muted uppercase tracking-wide">Energized</th>
              </tr>
            </thead>
            <tbody>
              {records.map((rec: TelemetryRecord) => (
                <tr key={rec.id} className="border-b border-grid-border/60 hover:bg-grid-surface-alt transition-colors">
                  <td className="px-5 py-3 text-xs text-grid-text-muted whitespace-nowrap font-mono">
                    {new Date(rec.timestamp).toLocaleString()}
                  </td>
                  <td className="px-5 py-3 text-grid-text font-mono text-xs">#{rec.pole_id}</td>
                  <td className="px-5 py-3 text-grid-text font-mono text-xs">{rec.device_id}</td>
                  <td className="px-5 py-3">
                    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      EVENT_STYLES[rec.event] ?? 'bg-slate-100 text-slate-600 border border-slate-200'
                    }`}>
                      {rec.event}
                    </span>
                  </td>
                  <td className="px-5 py-3 text-grid-text text-xs">{rec.rssi} dBm</td>
                  <td className="px-5 py-3 text-grid-text text-xs">{rec.battery_mv} mV</td>
                  <td className="px-5 py-3 text-grid-text text-xs">{rec.firmware}</td>
                  <td className="px-5 py-3">
                    <span className={`inline-flex h-2.5 w-2.5 rounded-full ${rec.energized ? 'bg-emerald-500' : 'bg-red-500'}`} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
