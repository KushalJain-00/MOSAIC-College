import { useEffect, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import { ArrowUpRight, Menu, Pause, Play, Search, SkipForward, X } from 'lucide-react'
import { api } from './api'
import type { Dataset, View } from './api'
import { fullDate } from './charts'
import type { DeskProps } from './desk'
import { count, percent, rupees, sign, Status, words } from './ui'

export const workspaces = {
  overview: 'Command Center',
  markets: 'Market Explorer',
  live: 'Live Markets',
  trading: 'Trading Desk',
  risk: 'Risk Command Center',
  backtesting: 'Backtesting',
  strategy: 'Strategy Lab',
  options: 'Derivatives Lab',
  'monte-carlo': 'Monte Carlo Lab',
  portfolio: 'Portfolio Lab',
  ml: 'ML Research',
  data: 'Data Operations',
  system: 'System',
} as const

export type WorkspaceId = keyof typeof workspaces
export const currentWorkspace = (): WorkspaceId => {
  const hash = location.hash.slice(1)
  return Object.hasOwn(workspaces, hash) ? hash as WorkspaceId : 'overview'
}

const research = ['strategy', 'monte-carlo', 'ml'] as const
const markets = ['markets', 'live'] as const
const modules: { id: WorkspaceId; label: string; children?: readonly WorkspaceId[] }[] = [
  { id: 'overview', label: 'Dashboard' }, { id: 'markets', label: 'Markets', children: markets },
  { id: 'trading', label: 'Trading' }, { id: 'portfolio', label: 'Portfolio' }, { id: 'risk', label: 'Risk' },
  { id: 'backtesting', label: 'Backtest' }, { id: 'strategy', label: 'Quant Lab', children: research },
  { id: 'options', label: 'Derivatives' }, { id: 'data', label: 'Data' }, { id: 'system', label: 'Settings' },
]

function WorkspaceSearch() {
  const [query, setQuery] = useState('')
  const [expanded, setExpanded] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  const matches = (Object.entries(workspaces) as [WorkspaceId, string][]).filter(([id, label]) => {
    const name = modules.find(module => module.id === id)?.label ?? ''
    return `${id} ${label} ${name}`.toLowerCase().includes(query.trim().toLowerCase())
  })
  const choose = (id: WorkspaceId) => {
    location.hash = id
    setQuery('')
    setExpanded(false)
    document.getElementById('desk-content')?.focus()
  }
  useEffect(() => {
    const shortcut = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        input.current?.focus()
      }
    }
    window.addEventListener('keydown', shortcut)
    return () => window.removeEventListener('keydown', shortcut)
  }, [])
  return <form className="terminal-search" role="search" onSubmit={event => {
    event.preventDefault()
    if (matches[0]) choose(matches[0][0])
  }} onBlur={event => {
    if (!event.currentTarget.contains(event.relatedTarget)) setExpanded(false)
  }} onKeyDown={event => {
    if (event.key === 'Escape') {
      input.current?.focus()
      setExpanded(false)
    }
  }}>
    <label>
      <Search size={12} aria-hidden="true" />
      <input ref={input} value={query} onChange={event => { setQuery(event.target.value); setExpanded(true) }}
        onFocus={() => setExpanded(true)} placeholder="Find workspace" aria-label="Find workspace" />
      <kbd>Ctrl K</kbd>
    </label>
    {expanded && <ul aria-label="Matching workspaces">
      {matches.map(([id, label]) => <li key={id}><button type="button" onClick={() => choose(id)}>{label}</button></li>)}
      {matches.length === 0 && <li>No matching workspace</li>}
    </ul>}
  </form>
}

export function TerminalNavigation({ route }: { route: WorkspaceId }) {
  const [menuOpen, setMenuOpen] = useState(false)
  const menuButton = useRef<HTMLButtonElement>(null)
  const nav = useRef<HTMLElement>(null)
  const group = modules.find(module => module.children?.some(id => id === route))

  useEffect(() => { setMenuOpen(false) }, [route])
  useEffect(() => {
    if (menuOpen) nav.current?.querySelector<HTMLAnchorElement>('a[data-active="true"]')?.focus()
  }, [menuOpen])

  return <header className="terminal-header">
    <div className="terminal-top">
      <a className="terminal-brand" href="#overview" aria-label="MOSAIC College home">
        <span className="brand-mark" aria-hidden="true"><i /><i /><i /><i /></span>
        <strong>MOSAIC</strong><small>College</small>
      </a>
      <WorkspaceSearch />
      <div className="terminal-header-end">
        <a href="#live" className="terminal-feed"><Status>Live feed offline</Status></a>
        <button className="terminal-menu icon-button" ref={menuButton} onClick={() => setMenuOpen(!menuOpen)}
          aria-expanded={menuOpen} aria-controls="workspace-navigation" aria-label={menuOpen ? 'Close navigation' : 'Open navigation'}>
          {menuOpen ? <X size={18} /> : <Menu size={18} />}
        </button>
      </div>
    </div>
    <nav className="terminal-nav" id="workspace-navigation" aria-label="Workspaces" ref={nav}
      data-open={menuOpen} onKeyDown={event => {
        if (event.key === 'Escape' && menuOpen) {
          setMenuOpen(false)
          menuButton.current?.focus()
        }
      }}>
      {modules.map(module => {
        const active = module.id === route || module.children?.some(id => id === route)
        return <a href={'#' + module.id} key={module.id} data-active={Boolean(active)}
          aria-current={module.id === route ? 'page' : active ? 'location' : undefined}
          onClick={() => setMenuOpen(false)}><span>{module.label}</span></a>
      })}
    </nav>
    {group?.children && <nav className="terminal-subnav" aria-label={group.label + ' workspaces'}>
      {group.children.map(id => <a href={'#' + id} key={id} data-active={id === route} aria-current={id === route ? 'page' : undefined}>
        <span>{id === 'markets' ? 'Replay' : id === 'live' ? 'Live' : workspaces[id]}</span>
      </a>)}
    </nav>}
  </header>
}

export type ReplayDeskProps = DeskProps & { onSession: (view: View) => void }

export async function openReplay(view: View, onSession: ReplayDeskProps['onSession'], target: { dataset: Dataset } | { id: string }) {
  if (view.replay.state === 'running') {
    onSession(await api<View>('/sessions/' + view.replay.id + '/replay', { action: 'pause', speed: view.replay.speed }))
  }
  const next = 'id' in target ? await api<View>('/sessions/' + target.id)
    : await api<View>('/sessions', { dataset_id: target.dataset.id, warmup: Math.min(64, target.dataset.count - 1) })
  onSession(next)
}

function Transport({ view, busy, perform, onSession }: ReplayDeskProps) {
  const { replay } = view
  const [speed, setSpeed] = useState(replay.speed)
  const running = replay.state === 'running'
  const blocked = busy || replay.state === 'complete' || replay.state === 'error'
  const command = (action: 'start' | 'pause' | 'step', rate = speed) => perform(async () => {
    onSession(await api<View>('/sessions/' + replay.id + '/replay', { action, speed: rate }))
  })

  return <div className="terminal-transport" aria-label="Replay controls">
    <button className="terminal-play" disabled={blocked} onClick={() => void command(running ? 'pause' : 'start')}>
      {running ? <Pause size={14} /> : <Play size={14} />} {running ? 'Pause' : 'Start replay'}
    </button>
    <button disabled={blocked} aria-label="Step one bar" onClick={() => void command('step')}><SkipForward size={15} /> Step</button>
    <select aria-label="Replay speed" value={speed} disabled={blocked} onChange={event => {
      const rate = Number(event.target.value)
      setSpeed(rate)
      if (running) void command('start', rate)
    }}>
      {[0.5, 1, 2, 4, 8, 16].map(rate => <option key={rate} value={rate}>{rate}×</option>)}
    </select>
  </div>
}

export function ReplayToolbar({ route, desk }: { route: WorkspaceId; desk: ReplayDeskProps | null }) {
  const { view } = desk ?? {}
  const replay = view?.replay
  const latest = view?.candles.at(-1)
  const previous = view?.candles.at(-2)
  const change = latest && previous ? Number(latest.close) / Number(previous.close) - 1 : null
  const source = view?.dataset.kind === 'historical' ? 'Historical replay' : 'Synthetic replay'
  return <>
    <WorkspaceTitle route={route} />
    {desk && replay && view && <section className="terminal-context" aria-label="Replay context">
      <div className="terminal-context-title">
        <strong>{replay.symbol}</strong>
        <span className="terminal-context-unit">{view.dataset.currency} · {view.dataset.timeframe === '1d' ? 'Daily' : view.dataset.timeframe}</span>
        {latest && <strong>{rupees(Number(latest.close))}</strong>}
        {change !== null && <span className={sign(change)} title="Change from previous close">{change > 0 ? '+' : ''}{percent(change)}</span>}
      </div>
      <div className="terminal-context-clock">
        <span className="terminal-source">{source}</span>
        <time dateTime={replay.timestamp}>{fullDate(replay.timestamp)}</time>
      </div>
      <Transport key={replay.id} {...desk} />
      {replay.error && <p className="terminal-replay-error negative" role="alert">{replay.error}</p>}
    </section>}
  </>
}

export function WorkspaceTitle({ route }: { route: WorkspaceId }) {
  return <header className="terminal-workspace-tab"><h1>{workspaces[route]}</h1></header>
}

export function TerminalFooter({ view }: { view: View | null }) {
  if (!view) return <footer className="terminal-footer" aria-label="Terminal status">
    <a href="#live"><Status>Live feed offline</Status></a>
    <span>Simulation</span>
    <a className="terminal-footer-source" href="#data">Data sources <ArrowUpRight size={12} /></a>
  </footer>
  const { replay, account, dataset } = view
  const progress = 100 * replay.cursor / replay.total
  const tone = replay.state === 'running' ? 'positive' : replay.state === 'error' ? 'negative' : ''
  return <footer className="terminal-footer" aria-label="Replay status">
    <Status tone={tone}>{words(replay.state)}</Status>
    <span className="terminal-progress">
      <span className="terminal-progress-track" aria-hidden="true" style={{ '--replay-progress': progress + '%' } as CSSProperties} />
      {count(replay.cursor)} / {count(replay.total)} bars
    </span>
    <a href="#risk" className={account.kill_switch ? 'negative' : ''}>Order gate {account.kill_switch ? 'halted' : 'enabled'}</a>
    <span className="terminal-session-code">Session <code>{replay.id.slice(0, 8).toUpperCase()}</code></span>
    <a className="terminal-footer-source" href="#data" title={dataset.label + ' · ' + dataset.sha256}>
      <span>{dataset.label}</span><ArrowUpRight size={12} />
    </a>
  </footer>
}
