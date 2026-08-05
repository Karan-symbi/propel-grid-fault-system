import client from './client'

export interface SimulatorResponse {
  message: string
  scenario?: string
  validated?: boolean
  pole?: string
  event?: string
  seq?: number
  faults_detected?: number
  faults_injected?: number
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
  feeder_id?: string
  transformers_affected?: number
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

export interface DuplicateTelemetryResponse {
  scenario: string
  pole: string
  repeat_count: number
  accepted_count: number
  rejected_count: number
  message?: string
}

export async function simulateDuplicateTelemetry(pole_id: string, repeat_count: number): Promise<DuplicateTelemetryResponse> {
  const { data } = await client.post<DuplicateTelemetryResponse>('/simulate/duplicate-telemetry', {
    pole_id,
    repeat_count,
  })
  return data
}

export interface OutOfOrderTelemetryResponse {
  scenario: string
  pole: string
  rejected_stale_restore: boolean
  final_energized_state: boolean
  message?: string
}

export async function simulateOutOfOrderTelemetry(pole_id: string): Promise<OutOfOrderTelemetryResponse> {
  const { data } = await client.post<OutOfOrderTelemetryResponse>('/simulate/out-of-order-telemetry', {
    pole_id,
  })
  return data
}

export async function simulateDtFault(dt_id: string): Promise<SimulatorResponse> {
  const { data } = await client.post<SimulatorResponse>('/simulate/dt-fault', {
    dt_id,
  })
  return data
}

export async function simulateFeederFault(feeder_id: string): Promise<SimulatorResponse> {
  const { data } = await client.post<SimulatorResponse>('/simulate/feeder-fault', {
    feeder_id,
  })
  return data
}

export async function simulateStormMode(): Promise<SimulatorResponse> {
  const { data } = await client.post<SimulatorResponse>('/simulate/storm-mode')
  return data
}

