# Web desk

The React and TypeScript desk uses hash routes to keep offline refresh and deep links simple. The client renders server-provided account, market and experiment data. Replay runs on the server. While running, the client fetches updated snapshots from the API.

The terminal shell places workspace search, the module bar, and the active workspace tab above the screen. Press Ctrl+K or Cmd+K to search workspace names and Enter to open the first match. The replay workspaces share an observable timestamp, dataset label, start/pause/step controls, and an order-gate status strip. The Live Markets workspace shows a disconnected feed state with an empty market body.

On a desktop the Trading Desk uses a full-height watchlist and session list, a center chart above the blotter, and a right rail for the replay quote, order ticket, and execution rules. Only the active instrument has an observable mark in the watchlist. The ticket offers market, limit, stop and stop-limit order types. It displays the decision returned by the server and updates as the order lifecycle proceeds. The blotter links recent orders and fills to audit events and exports the full ledger.

The Command Center emphasizes marked equity, replay progress and the order gate. Its large chart is the visible price prefix. Positions and risk controls occupy distinct workspaces. Chart range, theme, side-panel width and active session are stored locally in the browser.

The default Obsidian theme uses Fincept Community v4.5.3’s palette, with a black canvas, amber selection and green and red market moves. JetBrains Mono is bundled for Obsidian. The seven other dark and light presets plus Scientific White use the same shell with their own semantic tokens and the locally bundled Geist font. [Fincept theme source](https://github.com/Fincept-Corporation/FinceptTerminal/blob/v4.5.3/fincept-qt/src/ui/theme/ThemeManager.cpp#L27-L71) · [JetBrains Mono license](https://github.com/JetBrains/JetBrainsMono/blob/master/OFL.txt) · [Geist source and license](https://github.com/vercel/geist-font)

At tablet widths the instrument list collapses into a drawer. At phone widths the module bar collapses into a menu and the Chart, Ticket, and Blotter are separate views. The desk supports keyboard navigation, visible focus, accessible names, text descriptions of chart data, status messages and scrollable tables.
