import type { ReactNode } from 'react'

export const number = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 })
const currency = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 })
export const money = (paise: number) => currency.format(paise / 100)
export const rupees = (value: number) => currency.format(value)
export const percent = (fraction: number) => number.format(fraction * 100) + '%'
export const count = (value: number) => number.format(value)
export const words = (value: string) => value.replaceAll('_', ' ').replaceAll('-', ' ')
export const evidence = (kind: string) => kind === 'historical' ? 'Historical backtest' : 'Synthetic simulation'
export const sign = (value: number) => value > 0 ? 'positive' : value < 0 ? 'negative' : ''
export const describe = (value: unknown): string => {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'number') return number.format(value)
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}
export const asObject = (value: unknown): Record<string, unknown> =>
  value && typeof value === 'object' && !Array.isArray(value) ? value as Record<string, unknown> : {}
export const asArray = (value: unknown): unknown[] => Array.isArray(value) ? value : []
export const asNumbers = (value: unknown): number[] => asArray(value).filter((item): item is number => typeof item === 'number')

export function Panel({ title, meta, tools, children, className = '' }: {
  title: string; meta?: string; tools?: ReactNode; children: ReactNode; className?: string
}) {
  return <section className={'panel ' + className}>
    <div className="panel-title"><div><h2>{title}</h2>{meta && <p>{meta}</p>}</div>{tools}</div>
    {children}
  </section>
}

export function KeyValues({ items }: { items: [ReactNode, ReactNode][] }) {
  return <dl className="key-values">{items.map(([label, value], i) => <div key={i}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
}

export function Table({ headers, rows, empty, keepHeaders = false }: { headers: string[]; rows: ReactNode[][]; empty: string; keepHeaders?: boolean }) {
  return <div className="table-scroll">{rows.length || keepHeaders
    ? <table><thead><tr>{headers.map((header, i) => <th key={i} scope="col">{header}</th>)}</tr></thead>
      <tbody>{rows.length
        ? rows.map((row, i) => <tr key={i}>{row.map((cell, j) => <td key={j}>{cell}</td>)}</tr>)
        : <tr><td className="table-empty" colSpan={headers.length}>{empty}</td></tr>}</tbody>
    </table>
    : <p className="empty">{empty}</p>}</div>
}

export function Status({ children, tone = '' }: { children: ReactNode; tone?: string }) {
  return <span className={'status ' + tone}><span className="dot" />{children}</span>
}

export function download(name: string, value: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }))
  const link = document.createElement('a')
  link.href = url
  link.download = name + '.json'
  link.click()
  URL.revokeObjectURL(url)
}
