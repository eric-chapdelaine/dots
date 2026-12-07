---
name: blocks
description: Return an app instead of a wall of text when the user must answer a series of questions, read a long multi-modal explanation, or comment on a flow. Write ~20 lines of JSON, open it, block on `blocks wait`, and read the transcript of what they did.
---

# Returning an app instead of text

Use `blocks` when the user has to **do** something with what you wrote: answer questions one at a
time, read something long with diagrams and folds, or point at specific steps of a flow. Writing
prose into chat and asking "what do you think?" is the thing this replaces.

The whole interface is one page: `~/.local/share/blocks/docs/CONTRACT.md`. The catalogue with the
current fields is `blocks blocks` — read that, not a stale memory of this file.

## The loop

```sh
blocks new my-app --template questions|explainer|flow   # or write ~/apps/my-app/app.json yourself
blocks check my-app                                     # must print "my-app: ok"
blocks open my-app                                      # opens the browser; server starts itself
blocks wait my-app                                      # blocks until they submit, prints the transcript
```

Then edit `~/apps/my-app/app.json`. An open page live-reloads in about half a second and keeps what
they already answered, so a multi-round conversation stays in one tab. Call `blocks wait my-app`
again for the next round.

- `blocks wait --any` returns on the first answer or comment instead of on submit. Use it for
  annotate-style apps, where a comment is the whole point and nothing is ever submitted.
- `blocks transcript my-app --json` when you want the session as data; the text form is usually
  better to read.
- `blocks wait ... --timeout 300` when you do not want to sit for fifteen minutes.

## Picking blocks

| the user needs to | use | they produce |
|---|---|---|
| answer a few questions | `deck` | one `answer` per card, then `submit` |
| read something long | `doc` | comments on headings, on selected text |
| point at steps of a flow | `diagram` | comments on a node or a numbered step |
| see your message in context | `note` | nothing |
| something nothing else does | `raw` | comments via `data-comment` anchors |

A deck card's `answer` is `yesno`, `rating` (max 3/5/7/10), `choice` (with `options`) or `text`.
Card ids are the answer keys, so name them for the answer: `storage`, not `card3`.

```json
{"id": "my-app", "title": "Three questions before I build it",
 "blocks": [
   {"type": "note", "text": "Swipe or press keys. No need to retype anything in chat."},
   {"type": "deck", "id": "q", "cards": [
     {"id": "scope", "q": "Replace the cron job or run beside it?", "answer": "yesno"},
     {"id": "urgency", "q": "How urgent is a first version?", "answer": "rating", "max": 5},
     {"id": "edge", "q": "Anything the flow must handle that I missed?", "answer": "text"}]}]}
```

## Reading the transcript

```
app onboarding · Three questions before I build it · 20:48 · 4 answers
deck q: 4/4 answered
  scope        yesno   yes
  storage      choice  SQLite file
  edge         text    (skipped)
comments
  guide/why-retries-are-needed (Why retries are needed): who owns the dead-letter table?
```

Rows are in spec order, not arrival order. `(skipped)` is a real answer you should honour — it means
"no opinion", not "ask me again". A comment's anchor tells you exactly where they were; the label is
what they were looking at. Act on the content, not just the count.

## Rules

- Two blocks cover most cases: `deck` for input, `doc` for explanation. Reach for `diagram` when the
  shape of a flow matters, `raw` almost never.
- Keep a deck to one screen of decisions. More than about six cards is a doc with a deck at the end.
- Never repeat their answers back in chat afterwards; the page already showed them, and the
  transcript is your receipt. Reply with the *decision* or the next artefact.
- `blocks check` before `blocks open`. An invalid block renders nothing and wastes their time.
- The page is localhost-only; `blocks open` must run on the machine with their browser.
- When you revise, edit the spec rather than writing a second app: they keep their scroll position
  and their answers survive a rewrite.

## Examples of the three shapes

- **Questions before work:** a `note` ("4 quick ones, then I build it"), then a `deck` of scope,
  urgency, storage and edge cases. Wait for the transcript, then build.
- **Explain something technical:** a `doc` with a ```` ```mermaid ```` fence, `<details>` for the
  small print, a table of trade-offs and a code block; they comment on the parts they doubt.
- **Whiteboard a new flow:** a `diagram` of the sequence with a one-line `caption` ("draft — I will
  revise this"), then `blocks wait --any`. Every comment names the node they clicked.
