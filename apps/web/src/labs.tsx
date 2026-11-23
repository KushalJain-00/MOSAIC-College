import { useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { ArrowDownToLine, ArrowUpRight } from 'lucide-react'
import { api } from './api'
import type { Dataset, Run, RunSummary, SessionSummary, View } from './api'
import { date, fullDate, SeriesChart } from './charts'
import type { DeskProps } from './desk'
import { asArray, asNumbers, asObject, describe, download, evidence, KeyValues, money, number, Panel, percent, rupees, Table, words } from './ui'

export const strategies = [
  ['moving_average', 'Moving-average crossover'],
  ['buy_and_hold', 'Buy and hold'],
  ['momentum', 'Momentum'],
  ['mean_reversion', 'Mean reversion'],
  ['volatility_target', 'Volatility targeting'],
]

function DatasetField({ datasets, defaultId }: { datasets: Dataset[]; defaultId: string }) {
  return <label>Dataset<select name="dataset" defaultValue={defaultId}>{datasets.map(d =>
    <option key={d.id} value={d.id}>{d.symbol} · {d.kind}</option>)}</select></label>
}

function RunHeader({ result }: { result: Run }) {
  return <div className="run-header">
    <span>{result.evidence === 'historical' && result.kind === 'ml' ? 'Historical ML evaluation' : evidence(result.evidence)} · Run <code>{result.run_id.slice(0, 8)}</code></span>
    <button onClick={() => download(result.kind + '-' + result.run_id, result)}><ArrowDownToLine size={14} /> Export JSON</button>
  </div>
}

type BacktestPoint = { timestamp: string; equity_paise: number; benchmark_equity_paise: number; drawdown_bps: number }
type BacktestSegment = {
  curve: BacktestPoint[]; metrics: Record<string, unknown>; benchmark_metrics: Record<string, unknown>
  trade_metrics: Record<string, unknown>; start: string; end: string
}
type BacktestRun = Run & { segments: Record<string, BacktestSegment>; hypothesis: Record<string, unknown> | null; limitations: string[]; trades: (View['fills'][number] & {segment: string; role: string})[] }

export function StrategyLab({ view, busy, perform, refresh }: DeskProps) {
  const active = view.replay.strategy
  return <div className="desk-grid">
    <Panel title="Replay strategy" meta={view.replay.symbol + ' · ' + view.dataset.kind}>
      <form className="panel-form" onSubmit={event => {
        event.preventDefault()
        const data = new FormData(event.currentTarget)
        void perform(async () => {
          await api('/sessions/' + view.replay.id + '/strategy', {
            name: data.get('name') || null, fast: Number(data.get('fast')), slow: Number(data.get('slow')), quantity: Number(data.get('quantity')),
          })
          await refresh()
        }, 'Replay strategy saved.')
      }}>
        <label>Signal<select name="name" defaultValue={active?.name ?? ''}><option value="">Manual execution</option>
          {strategies.map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label>
        <div className="form-grid">
          <label>Fast lookback<input name="fast" type="number" min="2" max="200" defaultValue={active?.fast ?? 10} required /></label>
          <label>Slow lookback<input name="slow" type="number" min="3" max="300" defaultValue={active?.slow ?? 30} required /></label>
          <label>Full target (shares)<input name="quantity" type="number" min="1" max="1000000" defaultValue={active?.quantity ?? 100} required /></label>
        </div><button className="primary" disabled={busy}>Apply strategy</button>
      </form>
    </Panel>
    <Panel title="Execution contract" meta="Causal strategy decisions">
      <KeyValues items={[
        ['Active strategy', active ? strategies.find(([id]) => id === active.name)?.[1] : 'Manual'],
        ['Signal timing', 'After a completed replay bar'], ['First eligible execution', 'Following bar'],
        ['Order gate', 'The same risk engine used by manual orders'],
      ]} /><div className="panel-form"><a className="text-button" href="#trading">Open Trading Desk <ArrowUpRight size={14} /></a></div>
    </Panel>
  </div>
}

const metric = (key: string, value: unknown) => {
  if (typeof value !== 'number') return describe(value)
  return ['return', 'volatility', 'drawdown', 'win_rate'].some(word => key.includes(word)) ? percent(value) : describe(value)
}

export function Backtesting({ view, datasets, busy, perform }: DeskProps) {
  const [result, setResult] = useState<BacktestRun | null>(null)
  const [period, setPeriod] = useState('holdout')
  const segment = result?.segments[period]
  const hypothesis = result?.hypothesis
  return <>
    <div className="desk-grid">
      <Panel title="Strategy and benchmark equity" meta="Solid strategy · dashed buy-and-hold benchmark" tools={
        <select aria-label="Evaluation window" value={period} onChange={e => setPeriod(e.target.value)}>
          <option value="train">Training</option><option value="validation">Validation</option><option value="holdout">Holdout</option>
        </select>
      }>
        <SeriesChart title="Strategy and benchmark equity in rupees" values={segment?.curve.map(p => p.equity_paise / 100) ?? []}
          second={segment?.curve.map(p => p.benchmark_equity_paise / 100)} labels={segment?.curve.map(p => date(p.timestamp))} />
        {segment && <div className="panel-caption">{fullDate(segment.start)} – {fullDate(segment.end)} · Each window begins with a fresh account.</div>}
      </Panel>
      <Panel title="Exploratory setup" meta="Chronological 60 / 20 / 20 split">
        <form className="panel-form" onSubmit={event => {
          event.preventDefault()
          const data = new FormData(event.currentTarget)
          void perform(async () => {
            setResult(await api<BacktestRun>('/backtests', {
              dataset_id: data.get('dataset'), strategy: data.get('strategy'), fast: Number(data.get('fast')), slow: Number(data.get('slow')),
            }))
          })
        }}>
          <DatasetField datasets={datasets} defaultId={view.replay.dataset_id} />
          <label>Strategy<select name="strategy">{strategies.map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></label>
          <div className="form-grid"><label>Fast<input name="fast" type="number" required defaultValue="10" min="2" max="200" /></label>
            <label>Slow<input name="slow" type="number" required defaultValue="30" min="3" max="300" /></label></div>
          <button className="primary" disabled={busy}>Run backtest</button>
        </form>
      </Panel>
    </div>
    {segment && result && <>
      <RunHeader result={result} />
      <div className="desk-grid">
        <Panel title="Performance comparison" meta={words(period)}>
          <Table headers={['Metric', 'Strategy', 'Benchmark']} empty="No metrics." rows={Object.entries(segment.metrics).map(([key, value]) =>
            [words(key), metric(key, value), metric(key, segment.benchmark_metrics[key])])} />
        </Panel>
        <div className="stack">
          <Panel title="Holdout hypothesis" meta="Paired circular moving-block bootstrap">
            {hypothesis ? <KeyValues items={[
              ['Mean daily excess', typeof hypothesis.mean_difference === 'number' ? (hypothesis.mean_difference * 100).toFixed(4) + '%' : '—'],
              ['Observations', describe(hypothesis.observations)],
              ['p-value', typeof hypothesis.p_value === 'number' ? hypothesis.p_value.toFixed(4) : '—'],
              ['95% interval', asNumbers(hypothesis.confidence_interval).map(value => (value * 100).toFixed(4) + '%').join(' to ') || '—'],
              ['Reject nonpositive mean', describe(hypothesis.reject_null)],
            ]} /> : <p className="empty">This holdout falls outside the test's supported sample size.</p>}
            {hypothesis?.status === 'degenerate_sample' && <p className="panel-caption">
              Paired excess returns have no measurable variation. The p-value and confidence interval are unavailable.
            </p>}
          </Panel>
          <Panel title="Model limitations"><ul className="notes">{result.limitations.map(item => <li key={item}>{item}</li>)}</ul></Panel>
        </div>
      </div>
      <Panel title="Drawdown"><SeriesChart title="Strategy drawdown (%)" values={segment.curve.map(point => point.drawdown_bps / 100)}
        labels={segment.curve.map(point => date(point.timestamp))} format={value => number.format(value) + '%'} /></Panel>
      <Panel title="Strategy fills">
        <Table headers={['Date', 'Side', 'Shares', 'Fill price', 'Fee']} empty="No strategy fills in this window."
          rows={result.trades.filter(fill => fill.segment === period && fill.role === 'strategy').slice(-50).map(fill =>
            [fullDate(fill.timestamp), fill.side, fill.quantity, money(fill.price_paise), money(fill.fee_paise)])} />
      </Panel>
    </>}
  </>
}

type Field = { key: string; label: string; initial: number | string; min?: number; max?: number; step?: number }
const optionFields: Field[] = [
  { key: 'spot', label: 'Spot (INR)', initial: 100, min: 0.01 },
  { key: 'strike', label: 'Strike (INR)', initial: 100, min: 0.01 },
  { key: 'years', label: 'Years to expiry', initial: 1, min: 0 },
  { key: 'volatility', label: 'Annual volatility (decimal)', initial: 0.20, min: 0 },
  { key: 'rate', label: 'Annual rate (decimal)', initial: 0.05 },
  { key: 'dividend_yield', label: 'Dividend yield (decimal)', initial: 0, min: 0 },
  { key: 'observed_price', label: 'Market premium (optional)', initial: '', min: 0 },
  { key: 'seed', label: 'Random seed', initial: 42, min: 0, step: 1 },
]
const monteFields: Field[] = [
  { key: 'initial_value', label: 'Starting value (INR)', initial: 10000000, min: 1 },
  { key: 'years', label: 'Years', initial: 1, min: 0 },
  { key: 'paths', label: 'Paths', initial: 2000, min: 100, max: 10000, step: 1 },
  { key: 'steps', label: 'Steps', initial: 60, min: 1, max: 250, step: 1 },
  { key: 'confidence', label: 'Confidence (decimal)', initial: 0.95, min: 0.5, max: 0.999, step: 0.001 },
  { key: 'seed', label: 'Random seed', initial: 42, min: 0, step: 1 },
]
const portfolioFields: Field[] = [
  { key: 'weight', label: 'Asset A weight (decimal)', initial: 0.6, min: 0, max: 1 },
  { key: 'correlation', label: 'Asset correlation', initial: 0.3, min: -1, max: 1 },
  { key: 'volA', label: 'Asset A annual volatility', initial: 0.20, min: 0 },
  { key: 'volB', label: 'Asset B annual volatility', initial: 0.12, min: 0 },
  { key: 'retA', label: 'Asset A expected return', initial: 0.06 },
  { key: 'retB', label: 'Asset B expected return', initial: 0.03 },
  { key: 'shockA', label: 'Asset A stress return', initial: -0.15, min: -1 },
  { key: 'shockB', label: 'Asset B stress return', initial: -0.08, min: -1 },
]

function Inputs({ fields }: { fields: Field[] }) {
  return <div className="form-grid">{fields.map(field => <label key={field.key}>{field.label}
    <input name={field.key} type="number" defaultValue={field.initial} min={field.min} max={field.max}
      step={field.step ?? 'any'} required={field.initial !== ''} /></label>)}</div>
}

function OptionResult({ result }: { result: Run }) {
  const mc = asObject(result.monte_carlo)
  const greek = asObject(result.greeks)
  const scenario = asArray(result.spot_scenarios).map(asObject)
  return <div className="stack">
    <Panel title="European option valuation" meta="Model price per option">
      <KeyValues items={[
        ['Black–Scholes', typeof result.price === 'number' ? rupees(result.price) : '—'],
        ['CRR binomial', typeof result.binomial_price === 'number' ? rupees(result.binomial_price) : '—'],
        ['Monte Carlo', typeof mc.price === 'number' ? rupees(mc.price) : '—'],
        ['95% Monte Carlo interval', asNumbers(mc.confidence_interval).map(rupees).join(' to ')],
        ['Implied volatility', typeof result.implied_volatility === 'number' ? percent(result.implied_volatility) : '—'],
        ...Object.entries(greek).map(([key, value]): [string, string] => [words(key), describe(value)]),
      ]} />
    </Panel>
    <Panel title="Spot sensitivities">
      <Table headers={['Spot shock', 'Model price', 'P&L per option']} empty="No scenarios."
        rows={scenario.map(item => [percent(Number(item.spot_shock)), rupees(Number(item.price)), rupees(Number(item.pnl_per_option))])} />
    </Panel>
  </div>
}

function MonteResult({ result }: { result: Run }) {
  const bands = asObject(result.path_bands)
  const distribution = asObject(result.return_histogram)
  return <div className="stack">
    <Panel title="Portfolio path bands" meta="Median and upper quantile · INR">
      <SeriesChart title="Median and upper portfolio value quantile in rupees"
        values={asNumbers(bands.median)} second={asNumbers(bands.upper)}
        labels={asNumbers(bands.years).map(value => number.format(value) + 'y')} />
    </Panel>
    <Panel title="Simulation statistics">
      <KeyValues items={[
        ['Mean terminal value', rupees(Number(result.mean_terminal_value))],
        ['Confidence interval for mean', asNumbers(result.mean_confidence_interval).map(rupees).join(' to ')],
        ['Loss value at risk', rupees(Number(result.loss_var))], ['Expected shortfall', rupees(Number(result.loss_expected_shortfall))],
        ['Probability of loss', percent(Number(result.probability_of_loss))],
        ['Mean maximum drawdown', percent(Number(result.mean_max_drawdown))],
      ]} />
    </Panel>
    <Panel title="Terminal return frequency">
      <SeriesChart title="Counts by terminal return bin" values={asNumbers(distribution.counts)}
        labels={asNumbers(distribution.edges).slice(0, -1).map(value => percent(value))} />
    </Panel>
  </div>
}

function PortfolioResult({ result }: { result: Run }) {
  const parts = (key: string) => asNumbers(result[key]).map(percent).join(' / ') || '—'
  return <Panel title="Allocation comparison" meta="Two model assets · annualized decimal inputs">
    <KeyValues items={[
      ['Expected return', percent(Number(result.expected_return))], ['Portfolio volatility', percent(Number(result.volatility))],
      ['Stress return', percent(Number(result.stress_return))], ['Risk contributions (A / B)', parts('risk_contributions')],
      ['Equal weights', parts('equal_weights')], ['Inverse-volatility weights', parts('inverse_volatility_weights')],
      ['Risk budget weights', parts('risk_budget_weights')], ['Volatility target weights', parts('volatility_target_weights')],
      ['Volatility target cash weight', percent(Number(result.volatility_target_cash_weight))],
    ]} />
  </Panel>
}

function MLResult({ result }: { result: Run }) {
  const partitions = Object.entries(asObject(result.partitions))
  const features = asArray(result.feature_names)
  const coefficients = asNumbers(result.standardized_coefficients)
  return <div className="stack">
    <Panel title="Chronological evaluation" meta="Next-close direction · logistic regression">
      <Table headers={['Window', 'Observations', 'Accuracy', 'Baseline', 'Confusion matrix']} empty="No partitions."
        rows={partitions.map(([name, values]) => {
          const item = asObject(values)
          return [name, describe(item.observations), percent(Number(item.accuracy)), percent(Number(item.baseline_accuracy)),
            <code>{describe(item.confusion_matrix)}</code>]
        })} />
    </Panel>
    <Panel title="Standardized coefficients" meta="Baseline uses the training majority class">
      <KeyValues items={features.map((feature, i) => [words(String(feature)), coefficients[i].toFixed(4)])} />
    </Panel>
    <Panel title="Recent holdout predictions">
      <Table headers={['Close index', 'Probability up', 'Predicted up', 'Actual up']}
        rows={asArray(result.holdout_predictions).map(asObject).map(row => [
          describe(row.target_close_index), percent(Number(row.up_probability)), describe(Boolean(row.predicted_up)), describe(Boolean(row.actual_up)),
        ])} empty="No holdout predictions." />
    </Panel>
  </div>
}

export function QuantLab({ type, view, datasets, busy, perform }: DeskProps & { type: 'options' | 'monte-carlo' | 'portfolio' | 'ml' }) {
  const [result, setResult] = useState<Run | null>(null)
  const fields = type === 'options' ? optionFields : type === 'monte-carlo' ? monteFields : portfolioFields
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const values = Object.fromEntries(fields.map(field => {
      const value = form.get(field.key)
      return [field.key, value === '' ? null : Number(value)]
    }))
    let endpoint: string = type
    let payload: object = values
    if (type === 'options') payload = { ...values, option_type: form.get('option_type') }
    if (type === 'portfolio') payload = {
      weights: [values.weight, 1 - Number(values.weight)], correlation: [[1, values.correlation], [values.correlation, 1]],
      volatilities: [values.volA, values.volB], expected_returns: [values.retA, values.retB], shocks: [values.shockA, values.shockB],
    }
    if (type === 'ml') { endpoint = 'ml/' + form.get('dataset'); payload = {} }
    void perform(async () => setResult(await api<Run>('/labs/' + endpoint, payload)))
  }
  const outputs: Record<typeof type, (props: { result: Run }) => ReactNode> = {
    options: OptionResult, 'monte-carlo': MonteResult, portfolio: PortfolioResult, ml: MLResult,
  }
  const Output = outputs[type]
  return <>
    {result && <RunHeader result={result} />}
    <div className="desk-grid">
      {result ? <Output result={result} /> : <Panel title="Experiment results"><p className="empty">Run the experiment to inspect the results and export the inputs.</p></Panel>}
      <Panel title="Model inputs" meta={type === 'ml' ? 'Chronological train, validation and holdout' : 'Synthetic model assumptions'}>
        <form className="panel-form" onSubmit={submit}>
          {type === 'options' && <label>Contract<select name="option_type"><option value="call">European call</option><option value="put">European put</option></select></label>}
          {type === 'ml' ? <DatasetField datasets={datasets} defaultId={view.replay.dataset_id} /> : <Inputs fields={fields} />}
          <button className="primary" disabled={busy}>{type === 'options' ? 'Price option' : type === 'portfolio' ? 'Analyze allocation' : type === 'ml' ? 'Evaluate classifier' : 'Run simulation'}</button>
        </form>
      </Panel>
    </div>
  </>
}

export function DataOperations({ view, datasets, perform, onSession }: DeskProps & { onSession: (v: View) => void }) {
  const [sessions, setSessions] = useState<SessionSummary[]>([])
  const [runs, setRuns] = useState<RunSummary[]>([])
  const [search, setSearch] = useState('')
  useEffect(() => {
    void perform(async () => {
      const [sessionRecords, runRecords] = await Promise.all([api<SessionSummary[]>('/sessions'), api<RunSummary[]>('/runs')])
      setSessions(sessionRecords)
      setRuns(runRecords)
    })
  }, [])
  return <>
    <Panel title="Dataset catalog" tools={<input aria-label="Search datasets" placeholder="Search datasets" value={search} onChange={e => setSearch(e.target.value)} />}>
      <Table headers={['Symbol', 'Evidence', 'Provider', 'Daily bars', 'Date range', 'Content hash']} empty="No datasets match the search."
        rows={datasets.filter(d => (d.symbol + d.kind + d.label).toLowerCase().includes(search.toLowerCase())).map(d =>
          [d.symbol, d.kind, d.label, d.count, fullDate(d.start) + ' – ' + fullDate(d.end), <code title={d.sha256}>{d.sha256.slice(0, 12)}</code>])} />
    </Panel>
    <div className="desk-grid">
      <Panel title="Recorded experiments">
        <Table headers={['Run', 'Model', 'Evidence', 'Export']} rows={runs.map(run =>
          [<code>{run.id.slice(0, 8)}</code>, words(run.kind), run.evidence, <button onClick={() => void perform(async () =>
            download(run.kind + '-' + run.id, await api('/runs/' + run.id)))}>Download</button>])} empty="No experiments recorded yet." />
      </Panel>
      <Panel title="Replay sessions">
        <Table headers={['Session', 'Dataset', 'Action']} rows={sessions.map(session =>
          [<code>{session.id.slice(0, 8)}</code>, session.dataset_id.split(':')[0],
          <button disabled={session.id === view.replay.id} onClick={() => void perform(async () => onSession(await api<View>('/sessions/' + session.id)))}>Open</button>])}
          empty="No replay sessions recorded yet." />
      </Panel>
    </div>
    <Panel title="Current dataset provenance" meta={view.dataset.symbol}>
      <KeyValues items={[['SHA-256', <code>{view.dataset.sha256}</code>],
        ...Object.entries(view.dataset.metadata).map(([key, value]): [string, string] => [words(key), describe(value)])]} />
    </Panel>
  </>
}
