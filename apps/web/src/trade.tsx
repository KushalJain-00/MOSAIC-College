import { useEffect, useId, useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowUpRight, ChevronDown, Plus, Search, ShieldCheck } from 'lucide-react'
import { api } from './api'
import type { AuditEvent, Order, SessionSummary, View } from './api'
import { fullDate } from './charts'
import { ExportLedger, MarketPanel, PositionsTable } from './desk'
import { openReplay } from './terminal'
import type { ReplayDeskProps } from './terminal'
import { count, KeyValues, money, Panel, percent, rupees, sign, Status, Table, words } from './ui'

const isOpen = (order: Order) => order.status === 'accepted' || order.status === 'partially_filled'
const orderTone = (status: string) => status === 'rejected' ? 'negative' : status === 'filled' ? 'positive' : ''
const reasons: Record<string, string> = {
  kill_switch: 'Order gate halted',
  insufficient_buying_power: 'Insufficient buying power',
  insufficient_inventory: 'Insufficient shares to sell',
  concentration_limit: 'Position concentration limit',
  gross_leverage_limit: 'Gross leverage limit',
  order_notional_limit: 'Order value limit',
  missing_market_mark: 'No observable market price',
  stale_market_mark: 'Market price is stale',
}
const orderReason = (reason: string) => reasons[reason] ?? words(reason)

function Instruments({ view, datasets, busy, perform, onSession }: ReplayDeskProps) {
  const id = useId()
  const [query, setQuery] = useState('')
  const [expanded, setExpanded] = useState(false)
  const [sessions, setSessions] = useState<SessionSummary[] | null>(null)
  const [sessionsError, setSessionsError] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const source = view.dataset.kind === 'synthetic' ? 'Synthetic replay' : 'Historical replay'
  const active = datasets.find(dataset => dataset.id === view.replay.dataset_id)
  const latest = view.candles.at(-1)
  const previous = view.candles.at(-2)
  const change = latest && previous ? Number(latest.close) / Number(previous.close) - 1 : null
  const matches = datasets.filter(dataset =>
    (dataset.symbol + ' ' + dataset.kind + ' ' + dataset.label).toLowerCase().includes(query.trim().toLowerCase()))

  useEffect(() => {
    let current = true
    api<SessionSummary[]>('/sessions')
      .then(list => { if (current) setSessions(list) })
      .catch(() => { if (current) setSessionsError(true) })
    return () => { current = false }
  }, [attempt])

  const open = (target: Parameters<typeof openReplay>[2]) => perform(async () => {
    await openReplay(view, onSession, target)
  })
  return <section className="instruments-panel panel" data-expanded={expanded}>
    <div className="panel-title">
      <h2>Watchlist</h2>
      <button className="instrument-drawer-toggle" aria-controls={id} aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>
        {view.replay.symbol} <ChevronDown size={14} />
      </button>
      <button className="new-replay" disabled={busy || !active?.id || active.count < 2}
        onClick={() => { if (active) void open({ dataset: active }) }}><Plus size={13} /> New replay</button>
    </div>
    <div className="instruments-body" id={id}>
      <label className="instrument-search"><Search size={14} aria-hidden="true" />
        <input type="search" aria-label="Find a replay dataset" placeholder="Find a symbol" value={query}
          onChange={event => setQuery(event.target.value)} />
      </label>
      <div className="instrument-columns" aria-hidden="true"><span>Symbol</span><span>Close</span><span>Chg %</span></div>
      <ul className="instrument-list" aria-label="Replay instruments">
        {matches.map(dataset => {
          const selected = dataset.id === view.replay.dataset_id
          return <li key={dataset.id}>
            {selected
              ? <div className="instrument-row" aria-current="true" title={`${source} · ${dataset.label}`}>
                <strong>{dataset.symbol}</strong><span>{latest ? rupees(Number(latest.close)) : '—'}</span>
                <span className={change === null ? '' : sign(change)}>{change === null ? '—' : (change > 0 ? '+' : '') + percent(change)}</span>
              </div>
              : <button className="instrument-row" aria-label={'Open replay for ' + dataset.symbol}
                title={`${dataset.label} · ${dataset.kind} · ${count(dataset.count)} bars`}
                disabled={busy || !dataset.id || dataset.count < 2} onClick={() => void open({ dataset })}>
                <strong>{dataset.symbol}</strong><span aria-hidden="true">—</span><span aria-hidden="true">—</span>
              </button>}
          </li>
        })}
      </ul>
      {matches.length === 0 && <p className="pane-note">No matching datasets.</p>}
      <div className="instrument-sessions">
        <h3>Recent sessions</h3>
        {sessionsError ? <p className="pane-note">Couldn’t load sessions. <button className="text-button" onClick={() => {
          setSessionsError(false)
          setAttempt(attempt + 1)
        }}>Retry</button></p> : sessions === null ? <p className="pane-note" role="status">Loading sessions…</p>
          : sessions.filter(session => session.id !== view.replay.id).slice(0, 5).map(session => {
            const dataset = datasets.find(item => session.dataset_id.split(':', 1)[0] === item.id)
            const name = dataset?.symbol ?? 'Saved replay'
            return <button className="instrument-session" key={session.id} disabled={busy} onClick={() => void open({ id: session.id })}
              aria-label={'Open ' + name + ' session ' + session.id.slice(0, 8).toUpperCase()}>
              <span>{name}</span><code>{session.id.slice(0, 8).toUpperCase()}</code>
            </button>
          })}
        {sessions?.every(session => session.id === view.replay.id) && <p className="pane-note">Only the current session.</p>}
      </div>
      <p className="instrument-source" title={view.dataset.sha256}><span>{source}</span><code>{view.dataset.sha256.slice(0, 12)}</code></p>
    </div>
  </section>
}

function Quote({ view }: { view: View }) {
  const latest = view.candles.at(-1)
  const previous = view.candles.at(-2)
  const change = latest && previous ? Number(latest.close) / Number(previous.close) - 1 : null
  return <Panel title="Replay quote" tools={<span className="pane-unit">{view.replay.symbol} · {view.dataset.currency}</span>} className="trade-quote">
    {latest ? <>
      <div className="trade-quote-mark">
        <div><small>Last observed close</small><strong>{rupees(Number(latest.close))}</strong></div>
        {change !== null && <div className={sign(change)} title="Change from previous observed close">
          {change > 0 ? '+' : ''}{percent(change)}<small>vs prior close</small>
        </div>}
      </div>
      <dl className="trade-quote-fields">
        {[['Open', latest.open], ['High', latest.high], ['Low', latest.low]].map(([label, price]) =>
          <div key={label}><dt>{label}</dt><dd>{rupees(Number(price))}</dd></div>)}
        <div><dt>Volume</dt><dd>{count(latest.volume)}</dd></div>
      </dl>
    </> : <p className="empty">Waiting for the first observable bar.</p>}
  </Panel>
}

const orderTypes = [
  ['market', 'MKT', 'Market'], ['limit', 'LMT', 'Limit'], ['stop', 'STP', 'Stop'], ['stop_limit', 'STL', 'Stop-limit'],
] as const

function OrderTicket({ view, busy, perform, refresh, onSubmitted }: ReplayDeskProps & { onSubmitted: () => void }) {
  const [orderType, setOrderType] = useState('market')
  const [side, setSide] = useState<'buy' | 'sell'>('buy')
  const [lastSubmission, setLastSubmission] = useState<Order | null>(null)
  const order = view.orders.find(item => item.id === lastSubmission?.id) ?? lastSubmission
  const unavailable = view.replay.state === 'complete' || view.replay.state === 'error'
  const feedback = order && (order.reason ? orderReason(order.reason)
    : order.status === 'accepted' ? 'Eligible from the next bar'
    : order.status === 'partially_filled' ? count(order.remaining_quantity) + ' shares remaining' : '')
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    void perform(async () => {
      const submitted = await api<Order>('/sessions/' + view.replay.id + '/orders', {
        side, quantity: Number(fields.get('quantity')), order_type: orderType,
        limit_price: fields.get('limit') || null, stop_price: fields.get('stop') || null,
        time_in_force: fields.get('duration'), client_order_id: crypto.randomUUID(),
      })
      setLastSubmission(submitted)
      onSubmitted()
      await refresh()
    })
  }
  return <Panel title="Order ticket" className="trade-ticket" tools={<Status tone={view.account.kill_switch ? 'negative' : ''}>
    {view.account.kill_switch ? 'Gate halted' : 'Simulated'}
  </Status>}>
    <form className="ticket-form" onSubmit={submit}>
      <fieldset className="side-picker">
        <legend className="visually-hidden">Side</legend>
        <label><input type="radio" name="side" value="buy" checked={side === 'buy'} onChange={() => setSide('buy')} /> Buy</label>
        <label><input type="radio" name="side" value="sell" checked={side === 'sell'} onChange={() => setSide('sell')} /> Sell</label>
      </fieldset>
      <fieldset className="side-picker ticket-types">
        <legend className="visually-hidden">Order type</legend>
        {orderTypes.map(([type, short, label]) => <label key={type} title={label}>
          <input type="radio" name="orderType" aria-label={label} checked={orderType === type} onChange={() => setOrderType(type)} />{short}
        </label>)}
      </fieldset>
      <div className="ticket-fields">
        <label className={orderType === 'market' ? 'ticket-wide' : undefined}>Shares<input name="quantity" type="number" required min="1" max="1000000000" step="1" defaultValue="25" /></label>
        {orderType.includes('limit') && <label>Limit (INR)<input name="limit" type="number" required min="0.01" step="0.01" /></label>}
        {orderType.includes('stop') && <label className={orderType === 'stop_limit' ? 'ticket-wide' : undefined}>Stop (INR)<input name="stop" type="number" required min="0.01" step="0.01" /></label>}
        <label className="ticket-wide">Time in force<select name="duration">
          <option value="gtc">Good till canceled</option><option value="day">One replay bar</option>
        </select></label>
      </div>
      <dl className="ticket-account">
        <div><dt>Buying power</dt><dd>{money(view.account.buying_power_paise)}</dd></div>
        <div><dt>Reserved cash</dt><dd>{money(view.account.reserved_cash_paise)}</dd></div>
      </dl>
      <button className="ticket-submit" disabled={busy || unavailable}>{side} {view.replay.symbol}</button>
      {order ? <div className={'ticket-feedback ' + orderTone(order.status)} role="status">
        <strong>Order #{order.id} · {words(order.status)}</strong>{feedback && <span>{feedback}</span>}
      </div> : <p className="ticket-hint">{unavailable ? 'This replay has no available next bar.'
        : 'Next-bar eligibility · Risk checked at submission and fill.'}</p>}
    </form>
  </Panel>
}

function ExecutionRules({ view }: { view: View }) {
  const { policy, execution } = view.account
  return <Panel title="Execution rules" className="trade-rules" tools={
    <a className="text-button" href="#risk">View risk <ArrowUpRight size={12} /></a>
  }>
    <KeyValues items={[
      ['Earliest fill', 'Next replay bar'],
      ['Fee rate', execution.fee_bps + ' bps'],
      ['Spread', execution.spread_bps + ' bps'],
      ['Slippage', execution.slippage_bps + ' bps'],
      ['Max position exposure', percent(Number(policy.max_position_bps) / 10000)],
      ['Order gate', <Status tone={view.account.kill_switch ? 'negative' : 'positive'}>{view.account.kill_switch ? 'Halted' : 'Enabled'}</Status>],
    ]} />
    <p><ShieldCheck size={13} /> Risk checks at submission and fill</p>
  </Panel>
}

type JournalTab = 'positions' | 'orders' | 'fills' | 'events'
const journalTabs: { id: JournalTab; name: string }[] = [
  { id: 'positions', name: 'Positions' }, { id: 'orders', name: 'Orders' }, { id: 'fills', name: 'Fills' }, { id: 'events', name: 'Events' },
]

function describeEvent(event: AuditEvent, view: View) {
  const { detail } = event
  if (typeof detail.reason === 'string') return orderReason(detail.reason)
  if (typeof detail.fill_id === 'number') {
    const fill = view.fills.find(item => item.id === detail.fill_id)
    const price = typeof detail.price_paise === 'number' ? money(detail.price_paise) : '—'
    const shares = typeof detail.quantity === 'number' ? count(detail.quantity) : '—'
    return 'Fill #' + detail.fill_id + ' · ' + shares + ' shares at ' + price + (fill ? ' · Fee ' + money(fill.fee_paise) : '')
  }
  if (typeof detail.initial_cash_paise === 'number') return 'Opening cash ' + money(detail.initial_cash_paise)
  if (typeof detail.stop_price_paise === 'number') return 'Stop at ' + money(detail.stop_price_paise)
  if (typeof detail.quantity === 'number') return [detail.symbol, detail.side, count(detail.quantity) + ' shares'].filter(Boolean).join(' · ')
  return '—'
}

function Blotter({ desk, tab, setTab, orderId, setOrderId }: {
  desk: ReplayDeskProps; tab: JournalTab; setTab: (tab: JournalTab) => void
  orderId: number | null; setOrderId: (id: number | null) => void
}) {
  const id = useId()
  const [filter, setFilter] = useState('all')
  const { view, busy, perform, refresh } = desk
  const counts = { positions: view.account.positions.length, orders: view.orders.length, fills: view.fills.length, events: view.events.length }
  const orders = [...view.orders].reverse().filter(order => filter === 'all' || (filter === 'open' ? isOpen(order) : order.status === filter))
  const events = view.events.filter(event => orderId === null || event.order_id === orderId)
  const orderLink = (order: number) => <button className="text-button blotter-order-link" onClick={() => {
      setOrderId(order)
      setTab('events')
      document.getElementById(id + '-events')?.focus()
    }}
    aria-label={'View events for order ' + order}>#{order}</button>
  return <section className="blotter panel" aria-label="Trading blotter">
    <header className="blotter-header">
      <div role="tablist" aria-label="Blotter views" className="blotter-tabs" onKeyDown={event => {
        const current = journalTabs.findIndex(item => item.id === tab)
        const nextIndex = event.key === 'Home' ? 0 : event.key === 'End' ? journalTabs.length - 1
          : event.key === 'ArrowLeft' ? (current + journalTabs.length - 1) % journalTabs.length
          : event.key === 'ArrowRight' ? (current + 1) % journalTabs.length : null
        if (nextIndex === null) return
        event.preventDefault()
        setTab(journalTabs[nextIndex].id)
        event.currentTarget.querySelectorAll('button')[nextIndex]?.focus()
      }}>
        {journalTabs.map(item => <button key={item.id} role="tab" id={id + '-' + item.id}
          aria-selected={tab === item.id} aria-controls={id + '-panel'} tabIndex={tab === item.id ? 0 : -1}
          onClick={() => { if (item.id === 'events') setOrderId(null); setTab(item.id) }}>
          <span>{item.name}</span><small>{count(counts[item.id])}</small>
        </button>)}
      </div>
      <ExportLedger {...desk} />
    </header>
    <div className="blotter-body" role="tabpanel" id={id + '-panel'} aria-labelledby={id + '-' + tab} tabIndex={0}>
      {tab === 'positions' && <PositionsTable view={view} keepHeaders />}
      {tab === 'orders' && <>
        <div className="blotter-filter"><span>Recent orders</span>
          <select aria-label="Filter orders" value={filter} onChange={event => setFilter(event.target.value)}>
            <option value="all">All orders</option><option value="open">Open</option><option value="filled">Filled</option>
            <option value="rejected">Rejected</option><option value="cancelled">Canceled</option><option value="expired">Expired</option>
          </select></div>
        <Table keepHeaders headers={['Order', 'Side', 'Type', 'Shares', 'Filled', 'Remaining', 'Status', 'Decision', 'Action']}
          rows={orders.map(order => [orderLink(order.id), order.side, words(order.order_type), count(order.quantity),
            count(order.filled_quantity), count(order.remaining_quantity), <Status tone={orderTone(order.status)}>{words(order.status)}</Status>,
            order.reason ? orderReason(order.reason) : order.status === 'accepted' ? 'Next bar' : '—',
            isOpen(order) ? <button className="text-button" disabled={busy} onClick={() => void perform(async () => {
              await api('/sessions/' + view.replay.id + '/orders/' + order.id + '/cancel', {})
              await refresh()
            }, 'Order #' + order.id + ' canceled.')}>Cancel</button> : '—'])}
          empty="No orders match this filter." />
      </>}
      {tab === 'fills' && <Table keepHeaders headers={['Order', 'Fill', 'Replay date', 'Side', 'Shares', 'Price', 'Fee']}
        rows={[...view.fills].reverse().map(fill => [orderLink(fill.order_id), '#' + fill.id, fullDate(fill.timestamp), fill.side,
          count(fill.quantity), money(fill.price_paise), money(fill.fee_paise)])} empty="No fills in this replay." />}
      {tab === 'events' && <>
        <div className="blotter-filter"><strong>{orderId === null ? 'Recent session events' : 'Order #' + orderId + ' events'}</strong>
          {orderId !== null && <button className="text-button" onClick={() => setOrderId(null)}>Show all events</button>}</div>
        <Table keepHeaders headers={['Event', 'Replay date', 'Order', 'Detail']}
          rows={(orderId === null ? [...events].reverse() : events).map(event => [words(event.kind), event.timestamp ? fullDate(event.timestamp) : 'Session open',
            event.order_id === null ? '—' : orderId !== null ? '#' + event.order_id : orderLink(event.order_id), describeEvent(event, view)])}
          empty="No matching events in this snapshot." />
      </>}
    </div>
    <div className="blotter-footer">
      <span>Equity <strong>{money(view.account.equity_paise)}</strong></span>
      <span>Cash <strong>{money(view.account.cash_paise)}</strong></span>
      <span>Unrealized P&amp;L <strong className={sign(view.account.unrealized_pnl_paise)}>{money(view.account.unrealized_pnl_paise)}</strong></span>
    </div>
  </section>
}

export function TradingDesk(desk: ReplayDeskProps) {
  const [tab, setTab] = useState<JournalTab>('positions')
  const [orderId, setOrderId] = useState<number | null>(null)
  const [pane, setPane] = useState<'Chart' | 'Ticket' | 'Blotter'>('Chart')
  return <div className="trade-desk" data-pane={pane}>
    <Instruments {...desk} />
    <div className="trade-mobile-tabs" role="group" aria-label="Trading panes">
      {(['Chart', 'Ticket', 'Blotter'] as const).map(item => <button key={item} aria-pressed={pane === item}
        onClick={() => setPane(item)}><span>{item}</span></button>)}
    </div>
    <MarketPanel view={desk.view} terminal />
    <div className="execution-pane">
      <Quote view={desk.view} />
      <OrderTicket {...desk} onSubmitted={() => { setOrderId(null); setTab('orders') }} />
      <ExecutionRules view={desk.view} />
    </div>
    <Blotter desk={desk} tab={tab} setTab={setTab} orderId={orderId} setOrderId={setOrderId} />
  </div>
}
