import client from './client'

export interface TransformerSummary {
  id: number
  dt_id: string
  feeder_id: string
  topology_source: string
  latitude: number
  longitude: number
  capacity_kva: number
  households_served: number
  created_at: string
}

export interface PoleData {
  id: number
  pole_id: string
  transformer_id: number
  feeder_id: string
  latitude: number
  longitude: number
  ward: string
  pincode: string | null
  seq_on_line: number | null
  parent_pole_id: number | null
  branch_id: number | null
  depth: number
  pole_type: string
  device_id: string | null
  has_device: boolean
  is_energized: boolean
  last_seq: number
  last_event: string
  last_seen: string
  created_at: string
}

export interface ConnectionData {
  id: number
  parent_pole_id: number
  child_pole_id: number
  inferred: boolean
  confidence: number
  created_at: string
}

export interface NetworkDetail {
  transformer: TransformerSummary
  poles: PoleData[]
  connections: ConnectionData[]
}

export async function fetchTransformers(): Promise<TransformerSummary[]> {
  const { data } = await client.get<TransformerSummary[]>('/network/transformers')
  return data
}

export async function fetchNetwork(transformerId: number): Promise<NetworkDetail> {
  const { data } = await client.get<NetworkDetail>(`/network/${transformerId}`)
  return data
}

export async function seedNetwork(): Promise<{ message: string }> {
  const { data } = await client.post<{ message: string }>('/network/seed')
  return data
}

export async function resetNetwork(): Promise<{ message: string }> {
  const { data } = await client.post<{ message: string }>('/network/reset')
  return data
}
