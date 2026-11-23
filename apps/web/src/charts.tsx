import { useId, useState } from 'react'
import type { Candle } from './api'

const axis = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2, notation: 'compact' })
const day = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' })
export const date = (timestamp: string) => day.format(new Date(timestamp))
export const fullDate = (timestamp: string) => new Intl.DateTimeFormat('en-IN', {
  day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata',
}).format(new Date(timestamp))

const width = 740, height = 290, left = 13, right = 685, top = 20, bottom = 252

function Grid({ low, high, plotBottom = bottom, format = axis.format }: {
  low: number; high: number; plotBottom?: number; format?: (n: number) => string
}) {
  return <>{Array.from({ length: 5 }, (_, index) => {
    const ratio = index / 4
    const y = top + (plotBottom - top) * ratio
    return <g key={y}>
      <line className="chart-grid" x1={left} x2={right} y1={y} y2={y} />
      <text x={right + 10} y={y + 4}>{format(high - ratio * (high - low))}</text>
    </g>
  })}</>
}

export function PriceChart({ candles, style = 'candles' }: { candles: Candle[]; style?: 'candles' | 'line' }) {
  const id = useId()
  const [hover, setHover] = useState<number | null>(null)
  if (!candles.length) return <p className="empty">The replay has no visible bars.</p>
  const maximum = Math.max(...candles.map(c => Number(c.high)))
  const minimum = Math.min(...candles.map(c => Number(c.low)))
  const pad = Math.max((maximum - minimum) * 0.10, maximum * 0.001)
  const low = minimum - pad, high = maximum + pad
  const priceBottom = bottom - 34
  const spacing = (right - left) / candles.length
  const volumeMax = Math.max(1, ...candles.map(c => c.volume))
  const x = (i: number) => left + spacing * (i + 0.5)
  const y = (price: string) => top + ((high - Number(price)) / (high - low)) * (priceBottom - top)
  const active = Math.min(hover ?? candles.length - 1, candles.length - 1)
  const point = candles[active]
  // Keep the axis stable when switching between price views.
  const tickIndices = [...new Set(Array.from({ length: 5 }, (_, i) => Math.round(i * (candles.length - 1) / 4)))]
  return <figure className="chart">
    <figcaption className="chart-reading" aria-live="off">
      <strong>{fullDate(point.timestamp)}</strong>
      <span>O {point.open}</span><span>H {point.high}</span><span>L {point.low}</span><span>C {point.close}</span>
      <span>Vol {axis.format(point.volume)}</span>
    </figcaption>
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-labelledby={id}
      onPointerLeave={() => setHover(null)}
      onPointerMove={event => {
        const { left: ox, width: w } = event.currentTarget.getBoundingClientRect()
        const i = Math.floor(((event.clientX - ox) / w * width - left) / spacing)
        setHover(Math.min(candles.length - 1, Math.max(0, i)))
      }}>
      <title id={id}>Visible daily price and volume, in Indian rupees and shares</title>
      <Grid low={low} high={high} plotBottom={priceBottom} />
      {candles.map((c, index) => {
        const tone = Number(c.close) >= Number(c.open) ? 'chart-up' : 'chart-down'
        const center = x(index)
        const volumeHeight = 25 * (c.volume / volumeMax)
        const candlestickWidth = Math.max(1, Math.min(10, spacing * 0.62))
        return <g key={c.timestamp} className={tone}>
          <rect className="volume" x={center - candlestickWidth / 2} y={bottom - volumeHeight}
            width={candlestickWidth} height={volumeHeight} />
          {style === 'candles' && <>
            <line x1={center} x2={center} y1={y(c.high)} y2={y(c.low)} />
            <rect x={center - candlestickWidth / 2} y={Math.min(y(c.open), y(c.close))}
              width={candlestickWidth} height={Math.max(1, Math.abs(y(c.open) - y(c.close)))} />
          </>}
        </g>
      })}
      {style === 'line' && <polyline className="chart-line" points={candles.map((c, i) => x(i) + ',' + y(c.close)).join(' ')} />}
      {hover !== null && <line className="chart-crosshair" x1={x(active)} x2={x(active)} y1={top} y2={bottom} />}
      {tickIndices.map(i => <text key={i} x={Math.min(right - 8, Math.max(left + 14, x(i)))} y={height - 14} textAnchor="middle">{date(candles[i].timestamp)}</text>)}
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
