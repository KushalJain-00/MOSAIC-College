import { useEffect, useState } from 'react'
import { ArrowDownToLine, ArrowUpRight } from 'lucide-react'
import { api } from './api'
import type { Dataset, View } from './api'
import { date, fullDate, PriceChart } from './charts'
import { openReplay } from './terminal'
import type { ReplayDeskProps } from './terminal'
import { count, describe, download, KeyValues, money, Panel, percent, sign, Status, Table, words } from './ui'

export type Command = (task: () => Promise<unknown>, message?: string) => Promise<void>
export type DeskProps = { view: View; datasets: Dataset[]; busy: boolean; perform: Command; refresh: () => Promise<void> }

export function EquityStrip({ view }: { view: View }) {
  const a = view.account
  return <section className="equity-strip" aria-label="Portfolio metrics">
    <div className="lead-metric"><span>Portfolio equity</span><strong>{money(a.equity_paise)}</strong><small>INR · marked to replay close</small></div>
    <div><span>Net P&amp;L</span><strong className={sign(a.pnl_paise)}>{money(a.pnl_paise)}</strong><small>Realized {money(a.realized_pnl_paise)}</small></div>
    <div><span>Buying power</span><strong>{money(a.buying_power_paise)}</strong><small>Reserved {money(a.reserved_cash_paise)}</small></div>
    <div><span>Gross exposure</span><strong>{money(a.gross_exposure_paise)}</strong><small>{percent(a.gross_leverage_bps / 10000)} of equity</small></div>
  </section>
}

export function ReplaySessionPanel({ view, datasets, busy, perform, onSession }: ReplayDeskProps) {
  const { replay } = view
  const [selected, setSelected] = useState(replay.dataset_id)
  const dataset = datasets.find(item => item.id === selected)
  return <Panel title="Replay session" meta={replay.id.slice(0, 8).toUpperCase()} tools={
    <Status tone={replay.state === 'running' ? 'positive' : replay.state === 'error' ? 'negative' : ''}>{replay.state}</Status>
  }>
    <div className="replay-body">
      <label>Dataset<select value={selected} onChange={e => setSelected(e.target.value)}>
        {datasets.map(d => <option key={d.id} value={d.id}>{d.symbol} · {d.kind}</option>)}
      </select></label>
      <div className="replay-progress">
        <div><strong>{fullDate(replay.timestamp)}</strong><span>{replay.cursor} / {replay.total} bars</span></div>
        <progress max={replay.total} value={replay.cursor} aria-label="Replay progress" />
      </div>
      <button className="text-button" disabled={busy || !dataset || dataset.count < 2} onClick={() => {
        if (dataset) void perform(() => openReplay(view, onSession, { dataset }), 'Fresh replay session opened.')
      }}>{selected === replay.dataset_id ? 'New replay' : 'Load selected dataset'}<ArrowUpRight size={14} /></button>
    </div>
  </Panel>
}

export function MarketPanel({ view, terminal = false }: { view: View; terminal?: boolean }) {
  const [range, setRange] = useState(Number(localStorage.getItem('mosaic-range')) || 60)
  const [style, setStyle] = useState<'candles' | 'line'>('candles')
  const candles = view.candles.slice(-range)
  const last = candles.at(-1)
  const previous = candles.at(-2)
  const change = last && previous ? Number(last.close) / Number(previous.close) - 1 : null
  return <Panel title={terminal ? 'Price and volume' : view.replay.symbol}
    meta={terminal ? undefined : view.dataset.label + ' · Daily · INR'} tools={
    <div className="inline-controls"><select aria-label="Chart style" value={style}
      onChange={e => setStyle(e.target.value === 'line' ? 'line' : 'candles')}><option value="candles">Candles</option><option value="line">Line</option></select>
    <select aria-label="Chart range" value={range} onChange={e => { setRange(Number(e.target.value)); localStorage.setItem('mosaic-range', e.target.value) }}>
      {[20, 60, 120].map(n => <option key={n} value={n}>{n} bars</option>)}
    </select></div>
  } className={terminal ? 'market-panel trade-chart' : 'market-panel'}>
    {!terminal && <div className="quote"><strong>{last ? money(Number(last.close) * 100) : '—'}</strong>
      {change !== null && <span className={sign(change)}>{change > 0 ? '+' : ''}{percent(change)} <small>prev. close</small></span>}
    </div>}
    <PriceChart candles={candles} style={style} terminal={terminal} />
  </Panel>
}

export function PositionsTable({ view, keepHeaders }: { view: View; keepHeaders?: boolean }) {
  return <Table keepHeaders={keepHeaders} headers={['Instrument', 'Shares', 'Mark', 'Market value', 'Unrealized P&L']}
    rows={view.account.positions.map(p => [<strong>{p.symbol}</strong>, count(p.quantity), money(p.mark_price_paise),
      money(p.market_value_paise), <span className={sign(p.unrealized_pnl_paise)}>{money(p.unrealized_pnl_paise)}</span>])}
    empty="Positions appear here when a simulated order fills." />
}

export function PositionsPanel({ view }: { view: View }) {
  return <Panel title="Positions" meta={String(view.account.positions.length) + ' open'}>
    <PositionsTable view={view} />
  </Panel>
}

export function Activity({ view, compact = false }: { view: View; compact?: boolean }) {
  const events = [...view.events].reverse().slice(0, compact ? 6 : 100)
  return <Panel title={compact ? 'Session activity' : 'Audit trail'} meta={compact ? 'Latest decisions' : 'Committed events for this session'}>
    {compact
      ? <ul className="activity">{events.map(event => <li key={event.id}>
        <div><strong>{words(event.kind)}</strong>{event.order_id !== null && <small>Order #{event.order_id}</small>}</div>
        <time>{event.timestamp ? date(event.timestamp) : 'Session open'}</time></li>)}</ul>
      : <Table headers={['Event', 'Date', 'Order', 'Detail']} rows={events.map(event => [
        words(event.kind), event.timestamp ? fullDate(event.timestamp) : 'Session open',
        event.order_id === null ? '—' : '#' + event.order_id, <code>{JSON.stringify(event.detail)}</code>,
      ])} empty="No audit events." />}
  </Panel>
}

export function RiskDesk({ view, busy, perform, refresh }: DeskProps) {
  const [shock, setShock] = useState(-15)
  const [stress, setStress] = useState<Record<string, unknown> | null>(null)
  const [stressTimestamp, setStressTimestamp] = useState('')
  const a = view.account
  return <>
    <EquityStrip view={view} />
    <div className="desk-grid">
      <Panel title="Exposure and limits" meta="Current account · INR">
        <KeyValues items={[
          ['Gross exposure', money(a.gross_exposure_paise)], ['Net exposure', money(a.net_exposure_paise)],
          ['Gross leverage', percent(a.gross_leverage_bps / 10000)], ['Current drawdown', percent(a.drawdown_bps / 10000)],
          ['Position concentration limit', percent(Number(a.policy.max_position_bps) / 10000)],
          ['Gross leverage limit', percent(Number(a.policy.max_gross_leverage_bps) / 10000)],
          ['Drawdown halt threshold', percent(Number(a.policy.max_drawdown_bps) / 10000)],
        ]} />
      </Panel>
      <div className="stack">
        <Panel title="Order gate" tools={<Status tone={a.kill_switch ? 'negative' : 'positive'}>{a.kill_switch ? 'Halted' : 'Enabled'}</Status>}>
          <div className="panel-form"><p className="hint">Halt cancels open orders and blocks new submissions. Existing positions remain marked.</p>
          <button className={a.kill_switch ? '' : 'danger'} disabled={busy} onClick={() => void perform(async () => {
            await api('/sessions/' + view.replay.id + '/kill-switch', { enabled: !a.kill_switch })
            await refresh()
          }, a.kill_switch ? 'Order gate re-enabled.' : 'Order gate halted.')}>{a.kill_switch ? 'Re-enable order gate' : 'Activate kill switch'}</button></div>
        </Panel>
        <Panel title="Price shock" meta="Synthetic stress scenario">
          <form className="panel-form" onSubmit={event => {
            event.preventDefault()
            void perform(async () => {
              setStress(await api('/sessions/' + view.replay.id + '/stress?shock_pct=' + shock))
              setStressTimestamp(view.replay.timestamp)
            })
          }}>
            <label>Uniform price shock (%)<input type="number" min="-100" max="100" step="0.1" value={shock}
              onChange={e => setShock(Number(e.target.value))} required /></label>
            <button disabled={busy}>Run stress test</button>
            {stress && <KeyValues items={[
              ['As of', fullDate(stressTimestamp)], ['Equity after shock', money(Number(stress.equity_after_paise))],
              ['Scenario loss', money(Number(stress.loss_paise))], ['Drawdown limit breached', describe(stress.drawdown_limit_breached)],
            ]} />}
          </form>
        </Panel>
      </div>
    </div>
    <Activity view={view} />
  </>
}

export function MarketExplorer({ view, perform }: DeskProps) {
  const [result, setResult] = useState<Record<string, unknown> | null>(null)
  const [resultAt, setResultAt] = useState('')
  const [window, setWindow] = useState(14)
  useEffect(() => { setResult(null) }, [view.replay.id])
  return <div className="desk-grid">
    <MarketPanel view={view} />
    <Panel title="Technical indicators" meta="Computed over visible data only">
      <form className="panel-form" onSubmit={event => {
        event.preventDefault()
        void perform(async () => {
          const data = await api<Record<string, unknown>>('/sessions/' + view.replay.id + '/indicators?window=' + window)
          setResult(data)
          setResultAt(String(Array.isArray(data.timestamps) ? data.timestamps.at(-1) : view.replay.timestamp))
        })
      }}>
        <label>Lookback (bars)<input type="number" min="2" max="200" value={window} onChange={e => setWindow(Number(e.target.value))} required /></label>
        <button>Calculate indicators</button>
        {result && <KeyValues items={[
          ['As of', fullDate(resultAt)], ...['sma', 'momentum', 'rsi', 'macd', 'rolling_volatility', 'drawdown'].map((key): [string, string] =>
            [words(key), describe(Array.isArray(result[key]) ? result[key].at(-1) : null)]),
        ]} />}
      </form>
    </Panel>
  </div>
}

export function ExportLedger({ view, busy, perform }: DeskProps) {
  return <button disabled={busy} onClick={() => void perform(async () => download('ledger-' + view.replay.id, await api('/sessions/' + view.replay.id + '/ledger')))}>
    <ArrowDownToLine size={15} /> Export ledger
  </button>
}
