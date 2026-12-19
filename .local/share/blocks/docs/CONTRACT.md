# The blocks interface

Five surfaces, in the order you usually touch them: the **spec** an agent writes, the **events** a
page produces, the **transcript** an agent reads, the **CLI**, and the **HTTP API** the page uses.

---

## 1. The spec — `~/apps/<id>/app.json`

```json
{ "id": "onboarding",
  "title": "Three questions before I build it",
  "blocks": [ { "type": "note", "text": "…" },
              { "type": "deck", "id": "q", "cards": […] } ] }
```

- `id` — lowercase letters, digits, dashes. Must equal the directory name.
- `title` — the page heading and the first line of the transcript.
- `blocks` — at least one. `blocks blocks --json` lists what exists; `schema.py` is the source of
  truth and `blocks check` enforces it.
- Any block may have an `id`. It becomes the `block` field of every event it produces; without one
  the page uses `<type>-<index>`. A deck's queue is keyed by `block.id` + `card.id`, so give a deck
  an id (`"q"`) and give every card a meaningful one (`"storage"`, not `"card2"`).

### Blocks

| type | what it is | writes |
|---|---|---|
| `note` | a line of the agent's voice (markdown) | nothing |
| `deck` | one question per card: `yesno`, `rating` (max 3/5/7/10), `choice` (`options`), `text` | `answer` per card, `submit` at the end |
| `doc` | markdown + mermaid fences + `<details>` + tables + code + auto TOC; comment on a heading or on selected text | `comment` |
| `diagram` | mermaid source, clickable nodes, plus a numbered step list | `comment` |
| `raw` | your own inline HTML; `data-comment="anchor"` elements open the popover | `comment` |

Run `blocks blocks` for the fields, required flags and an example of each — that output is generated
from `schema.py`, so it cannot drift from the validator.

---

## 2. Events — `~/apps/<id>/events.jsonl`

One JSON object per line, append-only, in the order the user produced them.

```json
{"kind":"answer","block":"q","anchor":"storage","value":"SQLite","label":"Where should the queue live?","app":"onboarding","ts":1796608118.14}
{"kind":"comment","block":"guide","anchor":"why-retries-are-needed","label":"Why retries are needed","text":"who pages us?","app":"webhook-retry","ts":1796608252.86}
{"kind":"submit","app":"onboarding","ts":1796608122.86}
```

| field | meaning |
|---|---|
| `kind` | `answer`, `comment` or `submit` (`open` is reserved and unused) |
| `block` | the block's `id` |
| `anchor` | a card id · a heading slug · `text:<slug of the quoted text>` · `node:<mermaid element id>` · `fig:<id>` · `step-N` · a `data-comment` value |
| `value` | answer value: `true`/`false`, a number, an option string, or the typed text. `null` means **skipped** |
| `text` | the comment body |
| `label` | the visible text at the anchor, so a comment stays readable if the page is rewritten |
| `app`, `ts` | stamped by the server |

**Invariants**

- Append-only; the reader never rewrites the file.
- `submit` comes after the answers before it (the page keeps one promise chain).
- The last event for a `(block, anchor)` pair wins, so revising an answer or re-submitting a revised
  deck needs no cleanup.
- A torn last line (killed mid-write) is skipped, never hiding earlier events.

---

## 3. The transcript — what an agent reads

`blocks transcript <id>` (text) or `--json` (`{id, title, submitted, submitted_at, blocks, comments}`).

```
app onboarding · Three questions before I build it · 20:48 · 4 answers
deck q: 4/4 answered
  scope        yesno   yes
  urgency      rating  4
  storage      choice  SQLite file
  edge         text    (skipped)

app webhook-retry · How the webhook retry works · not submitted · 1 comment
comments
  guide/why-retries-are-needed (Why retries are needed): who owns the dead-letter table?
```

- Deck rows are printed in **spec order**, one per card that was answered at all.
- A skipped card is printed as `(skipped)` and still counts as answered — the count and the rows
  always agree.
- Comments are grouped last, each with its resolved anchor and the label the user was looking at.

---

## 4. CLI

| command | does | exit |
|---|---|---|
| `blocks new <id> [--template questions\|explainer\|flow] [--force]` | copy a template to `~/apps/<id>/app.json` | 0 · 1 |
| `blocks check <id>` | validate against `schema.py`; prints every problem | 0 ok · 1 problems |
| `blocks open <id> [--no-browser]` | start the server if needed, print the URL, open a browser | 0 · 1 |
| `blocks wait <id> [--any] [--timeout S] [--json]` | block until `submit` (or, with `--any`, until any new event), then print the transcript | 0 done · 2 timeout |
| `blocks transcript <id> [--json]` | print what the user has produced so far | 0 |
| `blocks list` | every app with its state and event count | 0 |
| `blocks blocks [--json]` | the block catalogue | 0 |
| `blocks serve [--port N] [--host H] [--verbose]` | run the server in the foreground | 0 |
| `blocks where` | the resolved home, apps dir, port, base URL | 0 |

`blocks check` and `blocks transcript` read files directly, so they work with the server down.
`blocks wait` is the only command that is meant to sit in a terminal for minutes.

---

## 5. HTTP API (used by the page, useful for scripts)

| route | returns |
|---|---|
| `GET /` | landing page listing every app |
| `GET /app/<id>` | the app shell |
| `GET /static/<path>` | kit files |
| `GET /api/schema` | the catalogue as JSON |
| `GET /api/apps` | `[{id, title, submitted, events}]` |
| `GET /api/apps/<id>` | `{spec, version}` — `version` is `app.json`'s mtime |
| `GET /api/apps/<id>/events[?since=N]` | `{events, count}` |
| `POST /api/apps/<id>/events` | append one event; `{ok, event, count}`; 400 on a bad kind or an empty comment |
| `GET /api/apps/<id>/transcript` | the transcript text |
| `GET /api/apps/<id>/assets/<path>` | files from the app's `assets/` directory |
| `GET /api/apps/<id>/live` | SSE: `{"type":"spec","version":…}` on rewrite, `{"type":"events","count":…}` on a new event |

The page reloads when the version it rendered differs from the one the server reports, on the SSE
event and again when the connection opens — so a rewrite that lands while the page is still loading
is not lost.

---

## Environment

| variable | default | meaning |
|---|---|---|
| `BLOCKS_HOME` | `~/.local/share/blocks` | where `server.py`, `schema.py`, `store.py`, `kit/`, `templates/` live |
| `BLOCKS_APPS` | `~/apps` | where apps live |
| `BLOCKS_PORT` | `8788` | server port |
