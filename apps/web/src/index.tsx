import { useCallback, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowUpRight, CandlestickChart, ChartNoAxesCombined, Database, FlaskConical, Gauge,
  Layers3, LayoutGrid, Menu, Network, ScanLine, Settings2, Shield, Sigma, SlidersHorizontal, X,
} from 'lucide-react'
import { api } from './api'
import type { Dataset, View } from './api'
import { fullDate } from './charts'
import {
  Activity, EquityStrip, ExportLedger, FillHistory, MarketExplorer, MarketPanel, OrderHistory, OrderPanel, PositionsPanel,
  ReplayControls, RiskDesk,
} from './desk'
import type { DeskProps } from './desk'
import { Backtesting, DataOperations, QuantLab, StrategyLab } from './labs'
import { KeyValues, Panel, Status } from './ui'
import './style.css'

const groups = [
  { name: 'Operations', routes: [
    { id: 'overview', name: 'Command Center', icon: LayoutGrid, description: 'Portfolio, replay and order-gate status.' },
    { id: 'trading', name: 'Trading Desk', icon: CandlestickChart, description: 'Simulated execution and the trade journal.' },
    { id: 'markets', name: 'Market Explorer', icon: ScanLine, description: 'Explore the chart and indicators from observed bars.' },
    { id: 'risk', name: 'Risk Command Center', icon: Shield, description: 'Inspect exposures, exercise stress and control the order gate.' },
  ] },
  { name: 'Research', routes: [
    { id: 'strategy', name: 'Strategy Lab', icon: SlidersHorizontal, description: 'Configure a causal signal for the current replay.' },
    { id: 'backtesting', name: 'Backtesting', icon: ChartNoAxesCombined, description: 'Compare a strategy with buy-and-hold across chronological windows.' },
    { id: 'options', name: 'Derivatives Lab', icon: Sigma, description: 'Price European options and inspect sensitivities.' },
    { id: 'monte-carlo', name: 'Monte Carlo Lab', icon: FlaskConical, description: 'Estimate portfolio distributions, intervals and tail losses.' },
    { id: 'portfolio', name: 'Portfolio Lab', icon: Layers3, description: 'Compare model allocations, risk budgets and stress outcomes.' },
    { id: 'ml', name: 'ML Research', icon: Network, description: 'Evaluate a fixed directional classifier against a chronological baseline.' },
  ] },
  { name: 'Workspace', routes: [
    { id: 'data', name: 'Data Operations', icon: Database, description: 'Trace dataset hashes, replay sessions and experiment records.' },
    { id: 'system', name: 'System', icon: Settings2, description: 'Configure desk preferences and inspect the audit trail.' },
  ] },
] as const
const routes = groups.flatMap(group => [...group.routes])
type Route = typeof routes[number]
const currentRoute = () => routes.find(route => route.id === location.hash.slice(1)) ?? routes[0]
const themes = [
  ['midnight', 'Institutional Midnight'], ['white', 'Scientific White'], ['amber', 'Amber Terminal'],
  ['ocean', 'Deep Ocean'], ['swiss', 'Swiss Quant'], ['violet', 'Obsidian Violet'], ['industrial', 'Industrial Control'],
  ['mono', 'Monochrome Research'], ['phosphor', 'Phosphor Terminal'],
]
const initialTheme = () => {
  const saved = localStorage.getItem('mosaic-theme')
  return themes.some(([id]) => id === saved) ? saved! : 'midnight'
}

function Brand() {
  return <a className="brand" href="#overview" aria-label="MOSAIC College home">
    <span className="brand-mark" aria-hidden="true"><i /><i /><i /><i /></span>
    <span><strong>MOSAIC</strong><small>College Quant Desk</small></span>
  </a>
}

function App() {
  const [route, setRoute] = useState(currentRoute)
  const [theme, setTheme] = useState(initialTheme)
  const [rail, setRail] = useState(Number(localStorage.getItem('mosaic-rail')) || 310)
  const [menu, setMenu] = useState(false)
  const [view, setView] = useState<View | null>(null)
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const active = useRef('')
  const actionPending = useRef(false)
  const menuButton = useRef<HTMLButtonElement>(null)
  const mobileMenu = useRef<HTMLElement>(null)

  const onSession = useCallback((next: View) => {
    active.current = next.replay.id
    localStorage.setItem('mosaic-session', next.replay.id)
    setView(next)
  }, [])

  const initialize = useCallback(async () => {
    try {
      setError('')
      const saved = localStorage.getItem('mosaic-session')
      const [list, next] = await Promise.all([
        api<Dataset[]>('/datasets'),
        saved ? api<View>('/sessions/' + saved).catch(() => api<View>('/sessions/default')) : api<View>('/sessions/default'),
      ])
      setDatasets(list)
      onSession(next)
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Could not open the desk.')
    }
  }, [onSession])

  useEffect(() => { void initialize() }, [initialize])
  useEffect(() => {
    const sync = () => { setRoute(currentRoute()); setMenu(false); window.scrollTo(0, 0) }
    const escape = (event: KeyboardEvent) => { if (event.key === 'Escape') { setMenu(false); menuButton.current?.focus() } }
    window.addEventListener('hashchange', sync)
    window.addEventListener('keydown', escape)
    return () => { window.removeEventListener('hashchange', sync); window.removeEventListener('keydown', escape) }
  }, [])
  useEffect(() => { if (menu) mobileMenu.current?.querySelector<HTMLElement>('a[aria-current="page"]')?.focus() }, [menu])
  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem('mosaic-theme', theme) }, [theme])

  const refresh = useCallback(async () => {
    const id = active.current
    if (!id) return
    const next = await api<View>('/sessions/' + id)
    if (active.current === id) setView(next)
  }, [])

  useEffect(() => {
    if (view?.replay.state !== 'running') return
    let fetching = false
    let alive = true
    const interval = window.setInterval(async () => {
      if (fetching || actionPending.current) return
      fetching = true
      const id = active.current
      try {
        const next = await api<View>('/sessions/' + id)
        if (alive && active.current === id && !actionPending.current) {
          setView(previous => previous && previous.replay.cursor > next.replay.cursor ? previous : next)
        }
      } catch (failure) {
        if (alive) setError(failure instanceof Error ? failure.message : 'Replay refresh failed.')
      } finally {
        fetching = false
      }
    }, 350)
    return () => { alive = false; clearInterval(interval) }
  }, [view?.replay.state, view?.replay.id])

  const perform = useCallback(async (task: () => Promise<unknown>, success?: string) => {
    if (actionPending.current) return
    actionPending.current = true
    setBusy(true)
    setError('')
    setMessage('')
    try {
      await task()
      if (success) setMessage(success)
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'The operation failed.')
    } finally {
      actionPending.current = false
      setBusy(false)
    }
  }, [])

  const props: DeskProps | null = view ? { view, datasets, busy, perform, refresh } : null
  return <div className="shell" data-ui style={{ ['--rail' as string]: rail + 'px' }}>
    <a className="skip" href="#desk-content" onClick={event => { event.preventDefault(); document.getElementById('desk-content')?.focus() }}>Skip to workspace</a>
    <header className="mobile-bar"><Brand /><button className="icon-button" aria-label={menu ? 'Close navigation' : 'Open navigation'}
      aria-expanded={menu} aria-controls="workspace-navigation" ref={menuButton} onClick={() => setMenu(!menu)}>{menu ? <X /> : <Menu />}</button></header>
    <aside className={'navigation' + (menu ? ' mobile-open' : '')} id="workspace-navigation" ref={mobileMenu}>
      <div className="desktop-brand"><Brand /></div>
      <nav aria-label="Workspaces">{groups.map(group => <div className="nav-group" key={group.name}>
        <p>{group.name}</p>
        {group.routes.map(item => <a href={'#' + item.id} key={item.id} aria-current={route.id === item.id ? 'page' : undefined}
          onClick={() => setMenu(false)}><item.icon size={16} strokeWidth={1.7} />{item.name}</a>)}
      </div>)}</nav>
      <div className="nav-footer"><Status>Paper trading</Status><small>Academic workspace</small></div>
    </aside>
    <main className="workspace" id="desk-content" tabIndex={-1}>
      <header className="title-row">
        <div><h1>{route.name}</h1><p>{route.description}</p></div>
        {view && <div className="title-status">
          <Status>{view.dataset.kind === 'historical' ? 'Historical replay' : 'Synthetic replay'}</Status>
          <time dateTime={view.replay.timestamp}>{fullDate(view.replay.timestamp)}</time>
        </div>}
      </header>
      {error && <div className="notice error" role="alert">{error}<button className="icon-button" aria-label="Dismiss error" onClick={() => setError('')}><X size={16} /></button></div>}
      {message && <div className="notice" role="status">{message}<button className="icon-button" aria-label="Dismiss message" onClick={() => setMessage('')}><X size={16} /></button></div>}
      {props && view
        ? <div className="content" key={route.id + ':' + view.replay.id}>
          <Workspace route={route} props={props} onSession={onSession} theme={theme} setTheme={setTheme} rail={rail} setRail={setRail} />
        </div>
        : <Panel title="Desk connection"><div className="panel-form"><p>{error ? 'The desk could not connect.' : 'Opening replay session…'}</p>
          {error && <button onClick={() => void initialize()}>Retry connection</button>}</div></Panel>}
    </main>
  </div>
}

function Workspace({ route, props, onSession, theme, setTheme, rail, setRail }: {
  route: Route; props: DeskProps; onSession: (next: View) => void
  theme: string; setTheme: (theme: string) => void; rail: number; setRail: (width: number) => void
}) {
  const { view } = props
  switch (route.id) {
    case 'overview':
      return <>
        <EquityStrip view={view} />
        <div className="desk-grid"><MarketPanel view={view} /><ReplayControls {...props} onSession={onSession} /></div>
        <div className="desk-grid">
          <PositionsPanel view={view} />
          <Panel title="Risk status" tools={<Shield size={16} aria-hidden="true" />}>
            <KeyValues items={[
              ['Order gate', <Status tone={view.account.kill_switch ? 'negative' : 'positive'}>{view.account.kill_switch ? 'Halted' : 'Enabled'}</Status>],
              ['Open orders', view.orders.filter(o => ['accepted', 'partially_filled'].includes(o.status)).length],
              ['Risk limits', <a className="text-button" href="#risk">Inspect policy <ArrowUpRight size={14} /></a>],
            ]} />
          </Panel>
        </div>
      </>
    case 'trading':
      return <>
        <div className="desk-grid"><div className="stack"><MarketPanel view={view} /><PositionsPanel view={view} /></div>
          <div className="stack"><OrderPanel {...props} /><ReplayControls {...props} onSession={onSession} /></div></div>
        <OrderHistory {...props} /><FillHistory view={view} />
      </>
    case 'markets': return <MarketExplorer {...props} />
    case 'risk': return <RiskDesk {...props} />
    case 'strategy': return <StrategyLab {...props} />
    case 'backtesting': return <Backtesting {...props} />
    case 'options': case 'monte-carlo': case 'portfolio': case 'ml': return <QuantLab {...props} type={route.id} />
    case 'data': return <DataOperations {...props} onSession={onSession} />
    case 'system':
      return <>
        <div className="desk-grid">
          <Panel title="Workspace preferences" meta="Saved locally in this browser">
            <div className="panel-form">
              <label>Theme<select value={theme} onChange={e => setTheme(e.target.value)}>
                {themes.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
              </select></label>
              <label>Desktop side panel width ({rail}px)<input type="range" min="270" max="400" step="10" value={rail} onChange={e => {
                setRail(Number(e.target.value)); localStorage.setItem('mosaic-rail', e.target.value)
              }} /></label>
              <KeyValues items={[[<><Gauge size={16} /> Execution</>, 'Locally simulated'], ['Active dataset', view.dataset.symbol]]} />
            </div>
          </Panel>
          <Panel title="Documentation and export" meta="Simulated account records">
            <div className="panel-form">
              <a className="text-button" href="/openapi.json" target="_blank" rel="noreferrer">Open API schema <ArrowUpRight size={14} /></a>
              <ExportLedger {...props} />
            </div>
          </Panel>
        </div>
        <Activity view={view} />
      </>
  }
}

createRoot(document.getElementById('root')!).render(<App />)
