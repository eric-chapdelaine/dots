# Add a block

Six steps, in this order, with the files you touch. The running example adds a `checklist` block:
a list of items with checkboxes that reports `{kind: "answer", anchor: "<item id>", value: true}`.

## 1. Describe it in `schema.py`

`BLOCKS["checklist"] = Block(...)` — `doc`, `fields`, `example`, optionally `check` for nested rules.
This is what `blocks check` enforces, what `blocks blocks` prints, and what `GET /api/schema`
serves. Nothing else may enforce structure; if it is not here, it is not part of the interface.

```python
"checklist": Block(
    doc="A list of items the user ticks off. Writes one answer per item.",
    fields={"items": (LIST, "list of {id, label}", True),
            "title": (STRING, "shown above the list", False)},
    example={"type": "checklist", "id": "checks",
             "items": [{"id": "tests", "label": "tests pass"},
                       {"id": "docs", "label": "docs updated"}]},
    check=_check_checklist,           # optional, same shape as _check_deck
),
```

## 2. Write `kit/blocks/<name>.js`

Export `render(block, host, ctx, blockId)`. It may be `async` (see `doc.js` and `diagram.js`, which
await mermaid).

```js
import { escapeHtml } from "../core.js";

export function render(block, host, ctx, blockId) {
  host.innerHTML = `${block.title ? `<h3>${escapeHtml(block.title)}</h3>` : ""}
    <ul class="checklist">${(block.items || []).map((item) =>
      `<li><label><input type="checkbox" data-id="${escapeHtml(item.id)}">
       ${escapeHtml(item.label)}</label></li>`).join("")}</ul>`;
  host.querySelectorAll("input[data-id]").forEach((box) => {
    box.addEventListener("change", () => {
      ctx.post({ kind: "answer", block: blockId, anchor: box.dataset.id, value: box.checked });
      ctx.remember(blockId, box.dataset.id, box.checked);
    });
  });
}
```

Rules for a block module:

- Everything the user does goes through `ctx.post(...)` — that is the only way to reach the agent.
- Nothing you write may leave the machine: no CDN, no fonts, no `fetch` to a third party.
- Use `ctx.openComment(blockId, anchor, label, rect)` for anything commentable; it resolves to
  `true` when the comment was posted, so you can mark the anchor (see `diagram.js`).
- Keep it a function of `block` and the current answers (`ctx.answersFor(blockId)`), so a
  live-reloaded spec renders the same state.

## 3. Register it in `kit/blocks/index.js`

```js
import * as checklist from "./checklist.js";
export const REGISTRY = { note, deck, doc, diagram, raw, checklist };
```

A type missing from `REGISTRY` renders as `unknown block type: …` in the page — which is the
signal that step 2 or 3 is unfinished.

## 4. Style it in `kit/style.css`

Prefix with the block type (`.checklist`, `.block-checklist`). Reuse the existing tokens
(`--bg --fg --dim --line --card --acc --ok --bad`) so the look stays consistent.

## 5. Add a template and a test

- `templates/checklist.json` — a complete, valid app that uses the block. It must pass
  `blocks check` under its own id.
- `tests/test_store.py` — if the block has nested rules, add one case for a good and a bad spec.
- `tests/e2e.py` — drive it once, the way a user would: render, click, and assert the event that
  landed in `events.jsonl`. Use `wait_events` rather than `sleep`.

`python3 -m unittest discover -s tests -v && python3 tests/e2e.py` must be green.

## 6. Document it in two places

- `docs/CONTRACT.md` — one row in the block table, and its anchor shape in the events table.
- `~/.pi/agent/skills/blocks/SKILL.md` — one line in the block summary if an agent should reach
  for it.

## When to annotate

If a user should be able to point at a part of your block, give those parts stable ids and call
`annotateSvg(svgElement, ctx, blockId, prefix)` in `core.js` (for anything SVG-shaped) or
`ctx.openComment(...)` directly. Two things matter:

- **The anchor must be stable across a rewrite**, because an agent edits the spec while comments
  exist. Counters (`step-3`) are acceptable when the list is stable; mermaid ids are not, so
  `diagram.js` stores the visible label too and the transcript shows both.
- **Send a label** with the comment. A comment with an id and a quote is actionable; an id alone
  forces the agent to guess what the user was looking at.
