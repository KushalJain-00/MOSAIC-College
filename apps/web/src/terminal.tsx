import { useEffect, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import { ArrowUpRight, ChevronRight, Menu, Pause, Play, Settings2, SkipForward, X } from 'lucide-react'
import { api } from './api'
import type { Dataset, View } from './api'
import { fullDate } from './charts'
import type { DeskProps } from './desk'
import { count, Status, words } from './ui'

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

const research = ['strategy', 'options', 'monte-carlo', 'portfolio', 'ml'] as const
const markets = ['markets', 'live'] as const
const modules: { id: WorkspaceId; label: string; children?: readonly WorkspaceId[] }[] = [
  { id: 'overview', label: 'Overview' }, { id: 'markets', label: 'Markets', children: markets },
  { id: 'trading', label: 'Trading' }, { id: 'risk', label: 'Risk' },
  { id: 'backtesting', label: 'Backtest' }, { id: 'strategy', label: 'Research', children: research },
  { id: 'data', label: 'Data' }, { id: 'system', label: 'System' },
]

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
      <div className="terminal-header-end">
        <a href="#system" className="settings-link" aria-label="Workspace settings" title="Workspace settings"><Settings2 size={15} /></a>
        <button className="terminal-menu icon-button" ref={menuButton} onClick={() => setMenuOpen(!menuOpen)}
          aria-expanded={menuOpen} aria-controls="workspace-navigation" aria-label={menuOpen ? 'Close navigation' : 'Open navigation'}>
          {menuOpen ? <X size={18} /> : <Menu size={18} />}
        </button>
      </div>
    </div>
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
  const source = view?.dataset.kind === 'historical' ? 'Historical replay' : 'Synthetic replay'
  return <section className="terminal-context" aria-label="Workspace context">
    <div className="terminal-context-title">
      <h1>{workspaces[route]}</h1>
      {view && <>
        <ChevronRight size={13} aria-hidden="true" />
        <strong>{replay?.symbol}</strong>
        <span className="terminal-context-unit">{view.dataset.currency} · {view.dataset.timeframe === '1d' ? 'Daily' : view.dataset.timeframe}</span>
      </>}
    </div>
    {desk && replay && <>
      <div className="terminal-context-clock">
        <span className="terminal-source">{source}</span>
        <time dateTime={replay.timestamp}>{fullDate(replay.timestamp)}</time>
      </div>
      <Transport key={replay.id} {...desk} />
      {replay.error && <p className="terminal-replay-error negative" role="alert">{replay.error}</p>}
    </>}
  </section>
}

export function ReplayFooter({ view }: { view: View }) {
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
