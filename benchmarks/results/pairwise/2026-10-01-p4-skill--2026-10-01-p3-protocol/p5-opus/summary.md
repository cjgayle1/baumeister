# Judge p5-opus: 2026-10-01-p4-skill against 2026-10-01-p3-protocol

- Kind: pairwise
- Model: `opus`
- Anchors: `docs/09-evaluation.md` to `### Worked examples`, sha256 `0af5eaab339e`
- Instructions: `judge-pairwise.md`, sha256 `868298880a48`
- Commit: `685577b4ad66759d7dd70c5e3ee983569ae5116f`
- Seal: `project-settings-only` and '--tools' '' '--permission-mode' 'dontAsk' '--no-session-persistence'

Written 2026-10-03T14:30:20-05:00. One row per id, its latest judgement; `costs.jsonl` holds every session. Costs are the list-price figures Claude Code reports.

| id | status | winner | order 1 | order 2 | cost |
|---|---|---|---|---|---|
| stone-cottage | judged | first | A | B | $0.47 |
| timber-house | judged | first | A | B | $0.53 |
| chapel | judged | tie | A | A | $0.48 |
| blacksmith | judged | second | B | A | $0.47 |
| farmhouse | judged | tie | B | B | $0.46 |
| watchtower | judged | first | A | B | $0.61 |
| tavern | judged | second | B | A | $0.52 |
| well-house | judged | tie | B | B | $0.41 |
| mill | judged | first | A | B | $0.45 |
| gatehouse | judged | second | B | A | $0.45 |

- All sessions: $4.84 over 20 sessions (costs.jsonl)
- Sessions with unknown cost: 0
