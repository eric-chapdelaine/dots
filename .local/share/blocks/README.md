# blocks — an app instead of a wall of text

A coding agent writes one JSON file, the user gets a real interface, and what the user does comes
back as a compact transcript the agent can act on.

```
agent ── writes app.json ──▶ page (note · deck · doc · diagram · raw)
   ▲                                    │
   │                                    ▼
   └── transcript ◀── `blocks wait` ◀── events.jsonl (answers, comments)
                          ▲
              agent edits app.json ──▶ the open page live-reloads
```

## Install (already done on this machine)

| path | what |
|---|---|
| `~/.local/bin/blocks` | the CLI an agent calls |
| `~/.local/share/blocks/` | the kit: server, schema, blocks, templates, docs |
| `~/apps/<id>/` | one directory per app: `app.json`, `events.jsonl`, `assets/` |
| `~/.pi/agent/skills/blocks/SKILL.md` | the skill that tells an agent how to use it |

`BLOCKS_HOME`, `BLOCKS_APPS` and `BLOCKS_PORT` override the three defaults (`~/.local/share/blocks`,
`~/apps`, `8788`).

## Five minutes

```sh
blocks serve                               # http://127.0.0.1:8788 (starts itself when needed)
blocks new demo --template questions       # write ~/apps/demo/app.json
blocks open demo                           # opens the browser
blocks wait demo                           # blocks until the user submits, prints the transcript
blocks transcript demo --json              # the same session as JSON
blocks blocks                              # the block catalogue: fields + example
```

`blocks new` has three starting points: `questions` (a deck), `explainer` (a doc) and `flow` (a
diagram). They are ordinary JSON: read one, change it, `blocks check` it.

## Interface

- [docs/CONTRACT.md](docs/CONTRACT.md) — spec, events, transcript, CLI, HTTP. The whole interface on
  one page; it is what to read before changing anything.
- [docs/ADD_A_BLOCK.md](docs/ADD_A_BLOCK.md) — the six steps to add a block, with the files to touch.

## Tests

```sh
python3 -m unittest discover -s tests -v     # validation + transcript, no browser
python3 tests/e2e.py                         # drives all four blocks in headless Chromium
```

`tests/e2e.py` starts its own server on a free port and a throwaway apps directory, so it never
touches `~/apps`. It skips when `chromium` is missing. Extend it when you add a block.

## Deliberate limits

- Localhost only, no authentication. `server.py --host 0.0.0.0` widens it; that is your call to make.
- No build step, no framework: ES modules, `marked` and `mermaid` vendored in `kit/vendor/`
  (both MIT). The page never makes a network request.
- Mermaid element ids shift when a diagram is edited, so a node comment stores the id **and** the
  visible label. Matching on the label would survive a rewrite; see `docs/ADD_A_BLOCK.md`.
- The deck is keyboard, click and drag; the drag is a shortcut, not a tinder animation.
