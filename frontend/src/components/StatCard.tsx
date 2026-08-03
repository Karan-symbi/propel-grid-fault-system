interface StatCardProps {
  label: string
  value: string | number
  icon: string
  accent?: string
  /** Optional subtle bottom border accent for visual hierarchy */
  borderAccent?: string
}

export default function StatCard({
  label,
  value,
  icon,
  accent = 'text-grid-accent',
  borderAccent,
}: StatCardProps) {
  return (
    <div
      className={`rounded-xl border border-grid-border bg-grid-surface p-5 card-shadow transition-shadow hover:card-shadow-md${
        borderAccent ? ` border-b-2 ${borderAccent}` : ''
      }`}
    >
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium text-grid-text-muted">{label}</p>
        <span className="text-lg">{icon}</span>
      </div>
      <p className={`mt-2 text-2xl font-bold ${accent}`}>{value}</p>
    </div>
  )
}
