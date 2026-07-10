import axios from 'axios'

export interface DemoScenario {
  scenario_id: string
  title: string
  description: string
  service_name: string
  alert_type: string
}

export interface InvestigationSummary {
  investigation_id: string
  event_id: string
  service_name: string
  alert_type: string
  status: string
  started_at: string
  finished_at: string | null
  requires_human_review: boolean
}

export interface TimelineEvent {
  event_type: string
  timestamp: string
  summary: string
  metadata: Record<string, unknown>
}

export interface InvestigationDetail {
  investigation_id: string
  status: string
  alert: Record<string, unknown>
  normalized_environment: string | null
  strategy_id: string | null
  tool_results: Record<string, unknown>[]
  report: Record<string, unknown> | null
  rendered_report: string | null
  timeline: TimelineEvent[]
  requires_human_review: boolean
  started_at: string
  finished_at: string | null
}

export interface AlertSubmitPayload {
  service_name: string
  alert_type: string
  severity: string
  environment: string
  endpoint?: string | null
  trace_id?: string | null
  error_message: string
  labels?: Record<string, string>
  scenario_id?: string | null
}

const client = axios.create({
  baseURL: '/',
  timeout: 60000,
})

export async function fetchDemoScenarios(): Promise<DemoScenario[]> {
  const { data } = await client.get<DemoScenario[]>('/api/v1/demo/scenarios')
  return data
}

export async function fetchInvestigations(): Promise<InvestigationSummary[]> {
  const { data } = await client.get<InvestigationSummary[]>('/api/v1/investigations')
  return data
}

export async function fetchInvestigation(id: string): Promise<InvestigationDetail> {
  const { data } = await client.get<InvestigationDetail>(`/api/v1/investigations/${id}`)
  return data
}

export async function submitInvestigation(payload: AlertSubmitPayload): Promise<InvestigationDetail> {
  const { data } = await client.post<InvestigationDetail>('/api/v1/alerts/investigate', payload)
  return data
}

export async function checkHealth(): Promise<boolean> {
  const { data } = await client.get<{ status: string }>('/health')
  return data.status === 'ok'
}
