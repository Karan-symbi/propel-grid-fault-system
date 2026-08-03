import client from './client'

export interface TelemetryRecord {
  id: number
  pole_id: number
  device_id: string
  event: string
  energized: boolean
  seq: number
  battery_mv: number
  rssi: number
  firmware: string
  timestamp: string
}

export async function fetchLatestTelemetry(): Promise<TelemetryRecord[]> {
  const { data } = await client.get<TelemetryRecord[]>('/telemetry/latest')
  return data
}
