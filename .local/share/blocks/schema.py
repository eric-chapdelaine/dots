"""The block catalogue: the one place that defines what an app may contain.

Three things read this file:

  blocks check <id>     validation, with the message a user or agent needs
  blocks blocks         the catalogue printed as text (an agent's reference)
  docs/CONTRACT.md      kept in step by hand; this file is the source of truth

To add a block: add an entry here, add kit/blocks/<name>.js, register it in
kit/blocks/index.js, and copy one example into templates/. See docs/ADD_A_BLOCK.md.
"""

# field kinds the validator understands
STRING, LIST, OBJECT, BOOL, INT = "string", "list", "object", "bool", "int"


class Block:
    def __init__(self, doc, fields, example, required=("type",), check=None):
        self.doc = doc
        self.fields = fields          # name -> (kind, description, required?)
        self.example = example
        self.required = required      # top-level keys beyond "type"
        self.check = check            # optional extra validation(spec_block) -> [errors]


def _check_deck(block):
    errors = []
    cards = block.get("cards")
    if not isinstance(cards, list) or not cards:
        return ["deck needs a non-empty cards list"]
    seen = set()
    for j, card in enumerate(cards):
        where = f"cards[{j}]"
        if not isinstance(card, dict):
            errors.append(f"{where}: must be an object")
            continue
        cid = card.get("id")
        if not isinstance(cid, str) or not cid:
            errors.append(f"{where}: id is required (it is the answer key)")
        elif cid in seen:
            errors.append(f"{where}: duplicate id {cid!r}")
        else:
            seen.add(cid)
        if not isinstance(card.get("q"), str) or not card["q"]:
            errors.append(f"{where}: q (the question) is required")
        answer = card.get("answer", "yesno")
        if answer not in ("yesno", "rating", "choice", "text"):
            errors.append(f"{where}: answer must be yesno, rating, choice or text (got {answer!r})")
        if answer == "choice" and not (isinstance(card.get("options"), list) and card["options"]):
            errors.append(f"{where}: answer 'choice' needs a non-empty options list")
        if answer == "rating" and card.get("max", 5) not in (3, 5, 7, 10):
            errors.append(f"{where}: rating max must be 3, 5, 7 or 10")
    return errors


BLOCKS = {
    "note": Block(
        doc="A line of the agent's voice. Markdown, no interaction.",
        fields={"text": (STRING, "markdown shown above the next block", True)},
        example={"type": "note", "text": "**Three quick ones** — answer or skip."},
    ),
    "deck": Block(
        doc="One question per card: swipe, click or keys. Writes {kind: answer} per card.",
        fields={
            "cards": (LIST, "list of {id, q, answer, hint?, options?, max?}", True),
        },
        example={"type": "deck", "id": "q", "cards": [
            {"id": "scope", "q": "Replace the cron job or run beside it?", "answer": "yesno",
             "hint": "replace = less code"},
            {"id": "urgency", "q": "How urgent is a first version?", "answer": "rating", "max": 5},
            {"id": "storage", "q": "Where should the queue live?", "answer": "choice",
             "options": ["Postgres", "Redis", "SQLite"]},
            {"id": "edge", "q": "Anything I missed?", "answer": "text"},
        ]},
        check=_check_deck,
    ),
    "doc": Block(
        doc="A multi-modal explanation: markdown, mermaid fences, <details>, tables, code, "
            "auto table of contents. Comment on a heading or on a text selection.",
        fields={"markdown": (STRING, "markdown; ```mermaid fences become diagrams", True)},
        example={"type": "doc", "id": "guide",
                 "markdown": "## Why\n\nText with **markdown**.\n\n```mermaid\nsequenceDiagram\n  A->>B: hi\n```"},
    ),
    "diagram": Block(
        doc="A flow the user can annotate by clicking a node, or a numbered step beside it. "
            "Writes {kind: comment, anchor: node:<id>|step-N}.",
        fields={
            "mermaid": (STRING, "mermaid source (sequence, flowchart, state)", True),
            "title": (STRING, "shown above the diagram", False),
            "caption": (STRING, "markdown under the diagram", False),
        },
        example={"type": "diagram", "id": "flow", "title": "checkout",
                 "mermaid": "sequenceDiagram\n  actor U as Customer\n  participant S as Shop\n  U->>S: buy\n  S-->>U: receipt"},
    ),
    "raw": Block(
        doc="Escape hatch: your own HTML, still on the comment channel. "
            "Elements with data-comment=\"anchor\" open the comment popover.",
        fields={"html": (STRING, "inline HTML; the kit has no network access", True)},
        example={"type": "raw", "html": "<div data-comment=\"promo\">a promo panel</div>"},
    ),
}

KINDS = {STRING: str, LIST: list, OBJECT: dict, BOOL: bool, INT: int}


def _validate_block(block, where, errors):
    if not isinstance(block, dict):
        errors.append(f"{where}: must be an object")
        return
    kind = block.get("type")
    spec = BLOCKS.get(kind)
    if spec is None:
        errors.append(f"{where}: unknown type {kind!r} (known: {', '.join(BLOCKS)})")
        return
    for name, (field_kind, _doc, required) in spec.fields.items():
        value = block.get(name)
        if value is None:
            if required:
                errors.append(f"{where}: {kind} needs {name!r} ({_doc})")
            continue
        if field_kind == INT and isinstance(value, bool):
            errors.append(f"{where}.{name}: must be a number")
        elif not isinstance(value, KINDS[field_kind]):
            errors.append(f"{where}.{name}: must be a {field_kind}")
    if spec.check:
        for message in spec.check(block):
            errors.append(f"{where}: {message}")


def validate(spec):
    """Return a list of human-readable problems; empty means valid."""
    errors = []
    if not isinstance(spec, dict):
        return ["the spec must be a JSON object"]
    if not isinstance(spec.get("id"), str) or not spec.get("id"):
        errors.append("id is required (lowercase letters, digits and dashes)")
    if not isinstance(spec.get("title"), str) or not spec["title"]:
        errors.append("title is required (it is the page heading)")
    blocks = spec.get("blocks")
    if not isinstance(blocks, list) or not blocks:
        return errors + ["blocks must be a non-empty list"]
    for i, block in enumerate(blocks):
        _validate_block(block, f"blocks[{i}]", errors)
    return errors


def catalogue():
    """The catalogue as data, for `blocks blocks --json` and for tooling."""
    return {
        name: {
            "doc": spec.doc,
            "fields": {field: {"kind": kind, "doc": doc, "required": required}
                       for field, (kind, doc, required) in spec.fields.items()},
            "example": spec.example,
        }
        for name, spec in BLOCKS.items()
    }


def render_catalogue():
    """The catalogue as text: what an agent reads instead of guessing."""
    out = []
    for name, spec in BLOCKS.items():
        out.append(f"{name}\n    {spec.doc}")
        for field, (kind, doc, required) in spec.fields.items():
            flag = " (required)" if required else ""
            out.append(f"      {field}: {kind}{flag} — {doc}")
        out.append(f"      example: {_one_line(spec.example)}")
        out.append("")
    out.append("every block may have an \"id\"; it becomes the event's `block` field.")
    return "\n".join(out)


def _one_line(value, limit=200):
    import json
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit - 1] + "…"
