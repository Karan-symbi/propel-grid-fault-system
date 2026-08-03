/**
 * StatusBadge — renders a colored pill for fault types, statuses,
 * and verification states. Colors use light-bg-friendly patterns:
 * bg-X-100 text-X-700 border border-X-200.
 */

const colorMap: Record<string, string> = {
  // Ticket statuses
  OPEN:          'bg-amber-100 text-amber-700 border border-amber-200',
  ACKNOWLEDGED:  'bg-blue-100 text-blue-700 border border-blue-200',
  CREW_ASSIGNED: 'bg-indigo-100 text-indigo-700 border border-indigo-200',
  IN_PROGRESS:   'bg-sky-100 text-sky-700 border border-sky-200',
  RESOLVED:      'bg-emerald-100 text-emerald-700 border border-emerald-200',

  // Verification statuses
  PENDING:  'bg-slate-100 text-slate-600 border border-slate-200',
  VERIFIED: 'bg-green-100 text-green-700 border border-green-200',
  FAILED:   'bg-red-100 text-red-700 border border-red-200',

  // Fault types
  SPAN_FAULT:     'bg-orange-100 text-orange-700 border border-orange-200',
  DT_FAULT:       'bg-purple-100 text-purple-700 border border-purple-200',
  FEEDER_FAULT:   'bg-rose-100 text-rose-700 border border-rose-200',
  DEVICE_FAILURE: 'bg-cyan-100 text-cyan-700 border border-cyan-200',

  // Topology
  recorded: 'bg-emerald-100 text-emerald-700 border border-emerald-200',
  unknown:  'bg-amber-100 text-amber-700 border border-amber-200',
}

interface StatusBadgeProps {
  value: string
}

export default function StatusBadge({ value }: StatusBadgeProps) {
  const colors = colorMap[value] ?? 'bg-slate-100 text-slate-600 border border-slate-200'
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${colors}`}>
      {value.replace(/_/g, ' ')}
    </span>
  )
}
