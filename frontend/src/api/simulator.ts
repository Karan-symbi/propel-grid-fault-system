import client from './client'

export interface SimulatorResponse {
  message: string
  scenario?: string
  validated?: boolean
  pole?: string
  event?: string
  seq?: number
  faults_detected?: number
  tickets_created?: number
  faults?: Array<{
    fault_type: string
    upstream_pole: string
    downstream_pole: string
    confidence: number
  }>
  verified_tickets?: number
  actual_fault_type?: string
  downstream_live_pole_used?: string
}

export async function simulateSpanFault(downstream_pole: string): Promise<SimulatorResponse> {
  const { data } = await client.post<SimulatorResponse>('/simulate/span-fault', {
    downstream_pole,
  })
  return data
}

export async function simulateDeviceFailure(pole: string): Promise<SimulatorResponse> {
  const { data } = await client.post<SimulatorResponse>('/simulate/device-failure', {
    pole,
  })
  return data
}

export async function simulateRestore(downstream_pole: string): Promise<SimulatorResponse> {
  const { data } = await client.post<SimulatorResponse>('/simulate/restore', {
    downstream_pole,
  })
  return data
}
