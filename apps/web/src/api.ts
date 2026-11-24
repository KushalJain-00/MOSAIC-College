export type Candle = { timestamp: string; open: string; high: string; low: string; close: string; volume: number }
export type Dataset = {
  id?: string; symbol: string; kind: 'synthetic' | 'historical'; label: string; version: string
  count: number; start: string; end: string; sha256: string; currency: string; timeframe: string
  metadata: Record<string, unknown>
}
export type Order = {
  id: number; symbol: string; side: string; quantity: number; order_type: string
  status: string; submitted_at: string; filled_quantity: number; remaining_quantity: number; reason: string | null
}
export type Fill = { id: number; order_id: number; timestamp: string; side: string; quantity: number; price_paise: number; fee_paise: number }
export type AuditEvent = { id: number; timestamp: string | null; order_id: number | null; kind: string; detail: Record<string, unknown> }
export type Position = { symbol: string; quantity: number; mark_price_paise: number; market_value_paise: number; unrealized_pnl_paise: number }
export type Account = {
  equity_paise: number; cash_paise: number; buying_power_paise: number; reserved_cash_paise: number
  pnl_paise: number; realized_pnl_paise: number; unrealized_pnl_paise: number; gross_exposure_paise: number
  net_exposure_paise: number; gross_leverage_bps: number; drawdown_bps: number; kill_switch: boolean
  positions: Position[]; policy: Record<string, number | null>; execution: Record<string, number>
}
export type Replay = {
  id: string; dataset_id: string; symbol: string; cursor: number; total: number; timestamp: string
  state: 'paused' | 'running' | 'complete' | 'error'; speed: number; error: string | null
  strategy: { name: string; fast: number; slow: number; quantity: number } | null
}
export type View = {
  replay: Replay; dataset: Dataset; account: Account; orders: Order[]
  fills: Fill[]; candles: Candle[]; events: AuditEvent[]
}
export type Run = {
  run_id: string; kind: string; evidence: 'synthetic' | 'historical'
} & Record<string, unknown>
export type RunSummary = { id: string; kind: string; evidence: string; created_at: string }
export type SessionSummary = { id: string; dataset_id: string; created_at: string }

export async function api<T>(path: string, payload?: object): Promise<T> {
  const response = await fetch('/api' + path, payload === undefined ? undefined : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
  })
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({ detail: null }))
    const message = Array.isArray(detail) ? detail.map(item => item.msg).join(' · ') : detail
    throw new Error(typeof message === 'string' ? message : 'Request failed (' + response.status + ').')
  }
  return response.json() as Promise<T>
}
