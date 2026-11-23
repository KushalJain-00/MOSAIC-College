# Architecture decisions

| Decision | Rationale | Implication |
| --- | --- | --- |
| Single FastAPI process with locally bundled React | Fits offline demo while keeping domains testable | Server and browser use same-origin JSON. |
| Separate SQLite ledger per replay session | Durable transactions and reset without discarding evidence | The runtime catalog pins dataset hashes. |
| Decimal ingress, integer paise in accounting | Exact data ingestion and deterministic ledger arithmetic | API money fields identify their units. |
| Seeded data ships by default | The workspace began without a historical series and rights record | Historical imports require explicit provenance. |
| esbuild bundles the client | Small build dependency surface | Runtime needs no CDN or separate dev server. |
