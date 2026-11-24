import { useEffect, useId, useRef, useState } from 'react'
import type { Candle } from './api'

const axis = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2, notation: 'compact' })
const day = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' })
export const date = (timestamp: string) => day.format(new Date(timestamp))
export const fullDate = (timestamp: string) => new Intl.DateTimeFormat('en-IN', {
  day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata',
}).format(new Date(timestamp))

const width = 740, height = 290, left = 13, right = 685, top = 20, bottom = 252

function Grid({ low, high, plotBottom = bottom, plotRight = right, format = axis.format, pinnedY }: {
  low: number; high: number; plotBottom?: number; plotRight?: number; format?: (n: number) => string; pinnedY?: number
}) {
  return <>{Array.from({ length: 5 }, (_, index) => {
    const ratio = index / 4
    const y = top + (plotBottom - top) * ratio
    return <g key={y}>
      <line className="chart-grid" x1={left} x2={plotRight} y1={y} y2={y} />
      {(pinnedY === undefined || Math.abs(y - pinnedY) > 16) &&
        <text x={plotRight + 9} y={y + 4}>{format(high - ratio * (high - low))}</text>}
    </g>
  })}</>
}

export function PriceChart({ candles, style = 'candles', terminal = false }: {
  candles: Candle[]; style?: 'candles' | 'line'; terminal?: boolean
}) {
  const id = useId()
  const svg = useRef<SVGSVGElement>(null)
  const [activeIndex, setActiveIndex] = useState<number | null>(null)
  const [keyboard, setKeyboard] = useState(false)
  const [viewport, setViewport] = useState({ width, height })
  const hasCandles = candles.length > 0

  useEffect(() => {
    if (!terminal || !svg.current) return
    const observer = new ResizeObserver(([entry]) => {
      const measuredWidth = Math.round(entry.contentRect.width)
      const measuredHeight = Math.round(entry.contentRect.height)
      if (measuredWidth >= 220 && measuredHeight >= 160) {
        setViewport(previous => previous.width === measuredWidth && previous.height === measuredHeight
          ? previous : { width: measuredWidth, height: measuredHeight })
      }
    })
    observer.observe(svg.current)
    return () => observer.disconnect()
  }, [terminal, hasCandles])

  if (!hasCandles) return <p className="empty">The replay has no visible bars.</p>
  const maximum = Math.max(...candles.map(c => Number(c.high)))
  const minimum = Math.min(...candles.map(c => Number(c.low)))
  const pad = Math.max((maximum - minimum) * 0.10, maximum * 0.001)
  const low = minimum - pad, high = maximum + pad
  const plotRight = terminal ? viewport.width - 66 : right
  const plotBottom = terminal ? viewport.height - 29 : bottom
  const volumeLane = terminal ? Math.min(61, Math.max(35, plotBottom * 0.17)) : 30
  const priceBottom = plotBottom - volumeLane - 4
  const spacing = (plotRight - left) / candles.length
  const volumeMax = Math.max(1, ...candles.map(c => c.volume))
  const x = (index: number) => left + spacing * (index + 0.5)
  const y = (price: string) => top + ((high - Number(price)) / (high - low)) * (priceBottom - top)
  const active = Math.min(activeIndex ?? candles.length - 1, candles.length - 1)
  const point = candles[active]
  const latest = candles[candles.length - 1]
  const tickCount = terminal ? Math.max(3, Math.min(7, Math.floor(viewport.width / 108))) : 5
  const ticks = [...new Set(Array.from({ length: tickCount }, (_, i) => Math.round(i * (candles.length - 1) / (tickCount - 1))))]
  const maxTicks = new Intl.NumberFormat('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  const formatPrice = (price: number) => Math.abs(price) < 10000 ? maxTicks.format(price) : axis.format(price)

  return <figure className="chart price-chart">
    <figcaption className="chart-reading" id={id + '-reading'} aria-live={keyboard ? 'polite' : 'off'}>
      <strong>{fullDate(point.timestamp)}</strong>
      <span>O {point.open}</span><span>H {point.high}</span><span>L {point.low}</span><span>C {point.close}</span>
      <span>Vol {axis.format(point.volume)}</span>
    </figcaption>
    <svg ref={svg} viewBox={`0 0 ${viewport.width} ${viewport.height}`} role="img" aria-labelledby={id}
      tabIndex={0} aria-describedby={id + '-reading'}
      onBlur={() => { setKeyboard(false); setActiveIndex(null) }}
      onKeyDown={event => {
        const next = event.key === 'ArrowLeft' ? active - 1 : event.key === 'ArrowRight' ? active + 1
          : event.key === 'Home' ? 0 : event.key === 'End' ? candles.length - 1 : null
        if (next === null) return
        event.preventDefault()
        setKeyboard(true)
        setActiveIndex(Math.min(candles.length - 1, Math.max(0, next)))
      }}
      onPointerLeave={() => { if (!keyboard) setActiveIndex(null) }}
      onPointerMove={event => {
        const { left: ox, width: w } = event.currentTarget.getBoundingClientRect()
        const i = Math.floor(((event.clientX - ox) / w * viewport.width - left) / spacing)
        setKeyboard(false)
        setActiveIndex(Math.min(candles.length - 1, Math.max(0, i)))
      }}>
      <title id={id}>Observed daily price and volume. Use left and right arrows to inspect bars.</title>
      <Grid low={low} high={high} plotBottom={priceBottom} plotRight={plotRight}
        format={terminal ? formatPrice : undefined} pinnedY={terminal ? y(latest.close) : undefined} />
      {terminal && <>
        {ticks.map(i => <line key={i} className="chart-grid" x1={x(i)} x2={x(i)} y1={top} y2={plotBottom} />)}
        <line className="chart-grid" x1={left} x2={plotRight} y1={plotBottom} y2={plotBottom} />
        <text x={plotRight + 9} y={plotBottom - volumeLane + 12}>{axis.format(volumeMax)}</text>
        <text x={plotRight + 9} y={plotBottom}>{'Vol'}</text>
        <line className="chart-last" x1={left} x2={plotRight} y1={y(latest.close)} y2={y(latest.close)} />
      </>}
      {candles.map((c, index) => {
        const tone = Number(c.close) >= Number(c.open) ? 'chart-up' : 'chart-down'
        const center = x(index)
        const volumeHeight = (volumeLane - 6) * (c.volume / volumeMax)
        const candleWidth = Math.max(1, Math.min(10, spacing * 0.64))
        return <g key={c.timestamp} className={tone}>
          <rect className="volume" x={center - candleWidth / 2} y={plotBottom - volumeHeight}
            width={candleWidth} height={volumeHeight} />
          {style === 'candles' && <>
            <line x1={center} x2={center} y1={y(c.high)} y2={y(c.low)} />
            <rect x={center - candleWidth / 2} y={Math.min(y(c.open), y(c.close))}
              width={candleWidth} height={Math.max(1, Math.abs(y(c.open) - y(c.close)))} />
          </>}
        </g>
      })}
      {style === 'line' && <polyline className="chart-line" points={candles.map((c, i) => x(i) + ',' + y(c.close)).join(' ')} />}
      {terminal && <g className="chart-last-label">
        <rect x={plotRight + 4} y={y(latest.close) - 10} width={61} height={20} rx={2} />
        <text x={plotRight + 34} y={y(latest.close) + 4} textAnchor="middle">{formatPrice(Number(latest.close))}</text>
      </g>}
      {activeIndex !== null && <g className="chart-crosshair">
        <line x1={x(active)} x2={x(active)} y1={top} y2={plotBottom} />
        {terminal && <line x1={left} x2={plotRight} y1={y(point.close)} y2={y(point.close)} />}
      </g>}
      {ticks.map(i => <text key={i} x={Math.min(plotRight - 8, Math.max(left + 14, x(i)))} y={viewport.height - 8} textAnchor="middle">{date(candles[i].timestamp)}</text>)}
    </svg>
  </figure>
}

export function SeriesChart({ title, values, second = [], labels = [], format }: {
  title: string; values: number[]; second?: number[]; labels?: string[]; format?: (n: number) => string
}) {
  const id = useId()
  if (!values.length) return <p className="empty">Run an experiment to plot this series.</p>
  const all = [...values, ...second]
  const min = Math.min(...all), max = Math.max(...all)
  const pad = Math.max((max - min) * 0.08, Math.abs(max) * 0.001, 0.000001)
  const low = min - pad, high = max + pad
  const x = (index: number) => left + (right - left) * index / Math.max(1, values.length - 1)
  const y = (n: number) => top + (bottom - top) * (high - n) / (high - low)
  const path = (points: number[]) => points.map((n, i) => x(i) + ',' + y(n)).join(' ')
  const ticks = [...new Set(Array.from({ length: 5 }, (_, i) => Math.round(i * (values.length - 1) / 4)))]
  return <figure className="chart">
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-labelledby={id}>
      <title id={id}>{title}</title>
      <Grid low={low} high={high} format={format} />
      <polyline className="chart-line" points={path(values)} />
      {second.length > 0 && <polyline className="chart-line secondary" points={path(second)} />}
      {ticks.map(i => <text key={i} x={Math.max(left + 14, Math.min(right - 12, x(i)))} y={height - 14} textAnchor="middle">{labels[i] || i + 1}</text>)}
    </svg>
  </figure>
}
