import client from './client'

export interface Incident {
  id: number
  ticket_number: string
  pin_code: string
  fault_type: string
  transformer_id: number
  upstream_pole_id: number
  downstream_pole_id: number
  upstream_pole: string
  downstream_pole: string
  confidence: number
  summary: string
  status: string
  verification_status: string
  detected_at: string
  resolved_at: string | null

  // Optional fields — available when backend joins/adds them (BACKEND DEPENDENCY)
  topology_source?: 'recorded' | 'unknown'
  households_affected?: number

  // Structured AI analysis fields — only present if backend stores them
  // (BACKEND DEPENDENCY — structured AI fields not yet on Incident model)
  executive_summary?: string | null
  probable_root_cause?: string | null
  customer_impact?: string | null
  recommended_action?: string | null
  priority?: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL' | null
}

export async function fetchIncidents(): Promise<Incident[]> {
  const { data } = await client.get<Incident[]>('/incidents/')
  return data
}

export async function updateIncidentStatus(
  incidentId: number,
  status: string
): Promise<Incident> {
  const { data } = await client.patch<Incident>(`/incidents/${incidentId}/status`, { status })
  return data
}
