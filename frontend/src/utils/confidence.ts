/**
 * Confidence tier utility — single source of truth.
 * Used by Incidents page and any future component that shows confidence.
 *
 * Thresholds:
 *   < 50%  → LOW     (red)
 *   50-75% → MEDIUM  (amber)
 *   > 75%  → HIGH    (green)
 */

export type ConfidenceTier = 'LOW' | 'MEDIUM' | 'HIGH'

export interface ConfidenceDisplay {
  tier: ConfidenceTier
  label: string
  pct: string
  /** Tailwind classes for the badge background + text */
  badgeClass: string
}

/** The thresholds — change here to update everywhere */
const THRESHOLDS = {
  low: 0.5,    // < 50%  → LOW
  medium: 0.75, // 50-75% → MEDIUM; > 75% → HIGH
} as const

export function getConfidenceTier(confidence: number): ConfidenceDisplay {
  const pct = `${(confidence * 100).toFixed(0)}%`

  if (confidence < THRESHOLDS.low) {
    return {
      tier: 'LOW',
      label: 'LOW',
      pct,
      badgeClass: 'bg-red-100 text-red-700 border border-red-200',
    }
  }

  if (confidence <= THRESHOLDS.medium) {
    return {
      tier: 'MEDIUM',
      label: 'MEDIUM',
      pct,
      badgeClass: 'bg-amber-100 text-amber-700 border border-amber-200',
    }
  }

  return {
    tier: 'HIGH',
    label: 'HIGH',
    pct,
    badgeClass: 'bg-emerald-100 text-emerald-700 border border-emerald-200',
  }
}
