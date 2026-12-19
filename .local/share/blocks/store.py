"""Where apps and events live, and how a session turns into text an agent can read.

An app is a directory:

    ~/apps/<id>/app.json      the spec the agent writes
    ~/apps/<id>/events.jsonl  one JSON object per user action, append-only
    ~/apps/<id>/assets/       optional images and files, served under /assets/

Nothing here talks to the network: the CLI reads files directly, so `blocks
transcript` works with the server down.
"""
import json
import os
import re
import time

APP_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}$")
HOME = os.environ.get("BLOCKS_HOME") or os.path.expanduser("~/.local/share/blocks")
APPS = os.environ.get("BLOCKS_APPS") or os.path.expanduser("~/apps")


def apps_dir():
    return APPS


def where():
    return {"home": HOME, "apps": APPS}


def app_dir(app_id):
    if not isinstance(app_id, str) or not APP_ID_RE.match(app_id):
        raise ValueError(f"bad app id {app_id!r}: use lowercase letters, digits and dashes")
    return os.path.join(apps_dir(), app_id)


def spec_path(app_id):
    return os.path.join(app_dir(app_id), "app.json")


def events_path(app_id):
    return os.path.join(app_dir(app_id), "events.jsonl")


def dbg_unknown_app(app_id):
    return (f"no app {app_id!r} in {apps_dir()} — create it with: "
            f"blocks new {app_id} --template questions")


def load_spec(app_id):
    try:
        with open(spec_path(app_id), encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        raise FileNotFoundError(dbg_unknown_app(app_id)) from None


def save_spec(app_id, spec):
    os.makedirs(app_dir(app_id), exist_ok=True)
    with open(spec_path(app_id), "w", encoding="utf-8") as fh:
        json.dump(spec, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


def spec_mtime(app_id):
    try:
        return os.stat(spec_path(app_id)).st_mtime
    except OSError:
        return 0


def read_events(app_id):
    events = []
    try:
        with open(events_path(app_id), encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    events.append(json.loads(line))
                except ValueError:
                    continue                  # a torn line never hides the rest
    except FileNotFoundError:
        pass
    return events


def append_event(app_id, event):
    """Append one event. Order matters: submit must follow the answers before it."""
    event = dict(event)
    event.setdefault("ts", time.time())
    event.setdefault("app", app_id)
    os.makedirs(app_dir(app_id), exist_ok=True)
    with open(events_path(app_id), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    return event


def submitted(events):
    return any(event.get("kind") == "submit" for event in events)


# -- the transcript --------------------------------------------------------

def _short(value, limit=200):
    if isinstance(value, bool):
        return "yes" if value else "no"
    text = str(value).replace("\n", " ")
    return text if len(text) <= limit else text[:limit - 1] + "…"


def session(app_id):
    """Answers, comments and submit time, resolved the way the transcript shows them."""
    spec = load_spec(app_id)
    events = read_events(app_id)
    answers, comments, submitted_at = {}, [], None
    for event in events:
        kind = event.get("kind")
        if kind == "answer":
            answers[(event.get("block"), event.get("anchor"))] = event.get("value")
        elif kind == "comment":
            comments.append(event)
        elif kind == "submit":
            submitted_at = event.get("ts")

    blocks = []
    for block in spec.get("blocks", []):
        if block.get("type") != "deck":
            continue
        block_id = block.get("id", "deck")
        rows = []
        for card in block.get("cards", []):
            key = (block_id, card.get("id"))
            if key not in answers:                       # never answered, not skipped
                continue
            value = answers[key]
            rows.append({"id": card.get("id"), "answer": card.get("answer", "yesno"),
                         "question": card.get("q"), "value": value,
                         "shown": "(skipped)" if value is None else _short(value)})
        blocks.append({"block": block_id, "type": "deck", "cards": rows,
                       "answered": len(rows), "total": len(block.get("cards", []))})

    return {
        "id": app_id,
        "title": spec.get("title", app_id),
        "submitted": submitted_at is not None,
        "submitted_at": submitted_at,
        "blocks": blocks,
        "comments": [{"block": c.get("block"), "anchor": c.get("anchor"), "label": c.get("label"),
                      "text": c.get("text")} for c in comments],
    }


def transcript(app_id):
    """The compact text an agent reads instead of the UI."""
    data = session(app_id)
    stamp = (time.strftime("%H:%M", time.localtime(data["submitted_at"]))
             if data["submitted_at"] else "not submitted")
    answer_count = sum(b["answered"] for b in data["blocks"])
    count = (f"{answer_count} answer{'' if answer_count == 1 else 's'}" if answer_count
             else "no answers yet")
    if data["comments"]:
        count += f", {len(data['comments'])} comment{'' if len(data['comments']) == 1 else 's'}"
    lines = [f"app {data['id']} · {data['title']} · {stamp} · {count}"]
    for block in data["blocks"]:
        lines.append(f"deck {block['block']}: {block['answered']}/{block['total']} answered")
        for row in block["cards"]:
            lines.append(f"  {row['id']:<12} {row['answer']:<7} {row['shown']}")
    if data["comments"]:
        lines.append("comments")
        for comment in data["comments"]:
            anchor = comment["anchor"] or "(unanchored)"
            label = f" ({comment['label']})" if comment["label"] else ""
            lines.append(f"  {comment['block']}/{anchor}{label}: {_short(comment['text'], 400)}")
    return "\n".join(lines) + "\n"
