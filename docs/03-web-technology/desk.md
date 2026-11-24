# Web desk

The React and TypeScript desk uses hash routes to keep offline refresh and deep links simple. The client renders server-provided account, market and experiment data. Replay runs on the server. While running, the client fetches updated snapshots from the API.

The terminal shell groups destinations across a compact module bar. The replay workspaces share an observable timestamp, dataset label, start/pause/step controls, and an order-gate status strip. The Live Markets workspace shows a disconnected feed state and contains no quotes or charts.

On a desktop the Trading Desk places the instrument and session list beside a price/volume chart and a quote and order-ticket column. A tabbed blotter below the chart links recent orders and fills to their audit events. The ticket displays the decision returned by the server and updates as the order lifecycle proceeds. Server risk and execution remain authoritative. The blotter exports the full ledger, which includes entries outside the recent snapshot.

The Command Center emphasizes marked equity, replay progress and the order gate. Its large chart is the visible price prefix. Positions and risk controls occupy distinct workspaces. Chart range, theme, side-panel width and active session are stored locally in the browser.

Scientific White uses a blue-gray ground and blue data trace. Institutional Midnight uses neutral dark surfaces, an amber selection line, and green and red price moves. The seven other themes substitute semantic tokens for the same layout. The Geist font is bundled locally. [Geist source and license](https://github.com/vercel/geist-font)

At tablet widths the instrument list collapses into a drawer. At phone widths the module bar collapses into a menu and the Chart, Ticket, and Blotter are separate views. The desk supports keyboard navigation, visible focus, accessible names, text descriptions of chart data, status messages and scrollable tables.
