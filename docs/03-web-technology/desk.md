# Web desk

The React and TypeScript desk uses hash routes to keep offline refresh and deep links simple. The client renders server-provided account, market and experiment data. Replay runs on the server. While running, the client fetches updated snapshots from the API.

The Command Center emphasizes marked equity, replay progress and the order gate. Its large chart is the visible price prefix. Positions and risk controls occupy distinct workspaces. Chart range, theme, side-panel width and active session are stored locally in the browser.

Scientific White uses a blue-gray ground and blue data trace. Institutional Midnight uses neutral dark surfaces and an ink-colored action. The seven other themes substitute semantic tokens for the same layout. The Geist font is bundled locally. [Geist source and license](https://github.com/vercel/geist-font)

The sidebar becomes a menu on smaller viewports. The desk supports keyboard navigation, visible focus, accessible names, text descriptions of chart data, status messages and scrollable tables.
