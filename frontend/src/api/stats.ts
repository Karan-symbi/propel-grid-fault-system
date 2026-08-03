import client from './client'

export interface Stats {
  total_transformers: number
  total_poles: number
  total_incidents: number
  open_incidents: number
  verified_incidents: number
  telemetry_records: number
  unknown_topology_percentage: number
  device_coverage_percentage: number
}

export async function fetchStats(): Promise<Stats> {
  const { data } = await client.get<Stats>('/stats/')
  return data
}
