import { useCallback, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { ArrowUpRight, Gauge, Shield, X } from 'lucide-react'
import { api } from './api'
import type { Dataset, View } from './api'
import {
  Activity, EquityStrip, ExportLedger, MarketExplorer, MarketPanel, PositionsPanel, ReplaySessionPanel, RiskDesk,
} from './desk'
import { Backtesting, DataOperations, QuantLab, StrategyLab } from './labs'
import { KeyValues, Panel, Status } from './ui'
import { currentWorkspace, ReplayFooter, ReplayToolbar, TerminalNavigation, workspaces } from './terminal'
import type { ReplayDeskProps, WorkspaceId } from './terminal'
import { TradingDesk } from './trade'
import './style.css'
import './terminal.css'

const themes = [
  ['midnight', 'Institutional Midnight'], ['white', 'Scientific White'], ['amber', 'Amber Terminal'],
  ['ocean', 'Deep Ocean'], ['swiss', 'Swiss Quant'], ['violet', 'Obsidian Violet'], ['industrial', 'Industrial Control'],
  ['mono', 'Monochrome Research'], ['phosphor', 'Phosphor Terminal'],
]
const initialTheme = () => {
  const saved = localStorage.getItem('mosaic-theme')
  return themes.some(([id]) => id === saved) ? saved! : 'midnight'
}

function App() {
  const [route, setRoute] = useState(currentWorkspace)
  const [theme, setTheme] = useState(initialTheme)
  const [rail, setRail] = useState(Number(localStorage.getItem('mosaic-rail')) || 310)
  const [view, setView] = useState<View | null>(null)
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const active = useRef('')
  const actionPending = useRef(false)
  const revision = useRef(0)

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
    const sync = () => { setRoute(currentWorkspace()); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', sync)
    return () => window.removeEventListener('hashchange', sync)
  }, [])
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
      const requestedRevision = revision.current
      try {
        const next = await api<View>('/sessions/' + id)
        if (alive && active.current === id && requestedRevision === revision.current && !actionPending.current) {
          setView(previous => previous && previous.replay.cursor > next.replay.cursor ? previous : next)
        }
      } catch (failure) {
        if (alive && active.current === id && requestedRevision === revision.current) {
          setError(failure instanceof Error ? failure.message : 'Replay refresh failed.')
        }
      } finally {
        fetching = false
      }
    }, 350)
    return () => { alive = false; clearInterval(interval) }
  }, [view?.replay.state, view?.replay.id])

  const perform = useCallback(async (task: () => Promise<unknown>, success?: string) => {
    if (actionPending.current) return
    actionPending.current = true
    revision.current += 1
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

  const desk: ReplayDeskProps | null = view ? { view, datasets, busy, perform, refresh, onSession } : null
  const trading = route === 'trading'
  const showReplay = trading || route === 'overview' || route === 'markets' || route === 'risk' || route === 'strategy'
  return <div className={'shell' + (trading ? ' is-trading' : '')} style={{ ['--rail' as string]: rail + 'px' }}>
    <a className="skip" href="#desk-content" onClick={event => { event.preventDefault(); document.getElementById('desk-content')?.focus() }}>Skip to workspace</a>
    <TerminalNavigation route={route} />
    <main className={trading ? 'workspace trading-workspace' : 'workspace'} id="desk-content" tabIndex={-1}>
      {showReplay ? <ReplayToolbar route={route} desk={desk} /> : <header className="title-row"><h1>{workspaces[route]}</h1></header>}
      {error && route !== 'live' && <div className="notice error" role="alert">{error}<button className="icon-button" aria-label="Dismiss error" onClick={() => setError('')}><X size={16} /></button></div>}
      {message && route !== 'live' && <div className="notice" role="status">{message}<button className="icon-button" aria-label="Dismiss message" onClick={() => setMessage('')}><X size={16} /></button></div>}
      {route === 'live' ? <Panel title="Feed not connected" className="live-empty">
        <p className="empty">Quotes will appear when a market data source is connected.</p>
      </Panel> : desk && view
        ? <div className={trading ? 'trading-content' : 'content'} key={route + ':' + view.replay.id}>
          <Workspace route={route} desk={desk} theme={theme} setTheme={setTheme} rail={rail} setRail={setRail} />
        </div>
        : <Panel title="Desk connection"><div className="panel-form"><p>{error ? 'The desk could not connect.' : 'Opening replay session…'}</p>
          {error && <button onClick={() => void initialize()}>Retry connection</button>}</div></Panel>}
    </main>
    {showReplay && view && <ReplayFooter view={view} />}
  </div>
}

function Workspace({ route, desk, theme, setTheme, rail, setRail }: {
  route: WorkspaceId; desk: ReplayDeskProps
  theme: string; setTheme: (theme: string) => void; rail: number; setRail: (width: number) => void
}) {
  const { view, onSession } = desk
  switch (route) {
    case 'overview':
      return <>
        <EquityStrip view={view} />
        <div className="desk-grid"><MarketPanel view={view} /><ReplaySessionPanel {...desk} /></div>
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
    case 'trading': return <TradingDesk {...desk} />
    case 'markets': return <MarketExplorer {...desk} />
    case 'risk': return <RiskDesk {...desk} />
    case 'strategy': return <StrategyLab {...desk} />
    case 'backtesting': return <Backtesting {...desk} />
    case 'options': case 'monte-carlo': case 'portfolio': case 'ml': return <QuantLab {...desk} type={route} />
    case 'data': return <DataOperations {...desk} onSession={onSession} />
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
              <ExportLedger {...desk} />
            </div>
          </Panel>
        </div>
        <Activity view={view} />
      </>
  }
}

createRoot(document.getElementById('root')!).render(<App />)
