import client from './client'

export interface ScheduledOutageCreate {
  scope: 'feeder' | 'dt'
  target_id: string
  start: string
  end: string
  reason?: string
}

export interface ScheduledOutageResponse {
  id: number
  scope: string
  target_id: string
  start: string
  end: string
  reason: string
}

export async function declareScheduledOutage(outage: ScheduledOutageCreate): Promise<ScheduledOutageResponse> {
  const { data } = await client.post<ScheduledOutageResponse>('/scheduled-outages/', outage)
  return data
}
