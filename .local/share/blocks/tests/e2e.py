"""End to end: the four things a user can do, driven in a real browser.

    python3 tests/e2e.py

Owns a server on a free port and a throwaway BLOCKS_APPS directory, so it never
touches ~/apps and can run while your own server is up. Skips when chromium is
missing. This is the test to extend when you add a block: drive it here once.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from cdp import Browser                                            # noqa: E402

CHROME = os.environ.get("BLOCKS_CHROME", "chromium")


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_http(url, timeout=10):
    import urllib.request
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=1) as res:
                if res.status == 200:
                    return True
        except Exception:                                          # noqa: BLE001
            pass
        time.sleep(0.1)
    raise SystemExit(f"server never answered at {url}")


def main():
    if not shutil.which(CHROME):
        print(f"skip: {CHROME} not installed")
        return 0

    env = dict(os.environ)
    apps = tempfile.mkdtemp(prefix="blocks-e2e-")
    port = free_port()
    env.update(BLOCKS_HOME=KIT, BLOCKS_APPS=apps, BLOCKS_PORT=str(port))
    base = f"http://127.0.0.1:{port}"
    server = subprocess.Popen([sys.executable, os.path.join(KIT, "server.py"), "--port", str(port)],
                              env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    browser = None
    failures = []

    def check(name, condition, detail=""):
        print(("ok   " if condition else "FAIL ") + name + (f" — {detail}" if detail and not condition else ""))
        if not condition:
            failures.append(name)

    try:
        wait_http(f"{base}/api/apps")

        def cli(*args):
            return subprocess.run([sys.executable, os.path.join(KIT, "blocks"), *args],
                                  env=env, capture_output=True, text=True)

        def wait_events(app, predicate, timeout=5):
            end = time.time() + timeout
            while time.time() < end:
                if predicate(events(app)):
                    return True
                time.sleep(0.1)
            return False

        def events(app):
            path = os.path.join(apps, app, "events.jsonl")
            try:
                with open(path, encoding="utf-8") as fh:
                    return [json.loads(line) for line in fh if line.strip()]
            except FileNotFoundError:
                return []

        # -- check / new ----------------------------------------------------
        cli("new", "questions", "--template", "questions")
        good = cli("check", "questions")
        check("check accepts a template", good.returncode == 0, good.stderr)
        spec_path = os.path.join(apps, "questions", "app.json")
        with open(spec_path) as fh:
            original = json.load(fh)
        broken = json.loads(json.dumps(original))
        broken["blocks"][-1]["type"] = "chart"
        with open(spec_path, "w") as fh:
            json.dump(broken, fh)
        bad = cli("check", "questions")
        check("check rejects an unknown block", bad.returncode == 1 and "unknown type 'chart'" in bad.stderr)
        with open(spec_path, "w") as fh:
            json.dump(original, fh, indent=2)

        browser = Browser()

        # -- deck ----------------------------------------------------------
        browser.navigate(f"{base}/app/questions")
        browser.wait("document.querySelector('.card.top')", label="deck card")
        for key, code, vk, text in (("y", "KeyY", 89, "y"), ("4", "Digit4", 52, "4"),
                                    ("1", "Digit1", 49, "1")):
            browser.key(key, code, vk, text)
            time.sleep(0.35)
        browser.wait("document.querySelector('textarea')", label="text card")
        browser.type_text("ship it friday")
        browser.key("Enter", "Enter", 13, "\r")
        browser.wait("document.querySelector('.summary')", label="summary")
        answers = [e for e in events("questions") if e["kind"] == "answer"]
        submits = [e for e in events("questions") if e["kind"] == "submit"]
        wait_events("questions", lambda ev: any(e["kind"] == "submit" for e in ev))
        answers = [e for e in events("questions") if e["kind"] == "answer"]
        check("deck posts answers in order, submit last",
              [a["anchor"] for a in answers if a["value"] is not None]
              == ["scope", "urgency", "storage", "edge"] or
              [a["anchor"] for a in answers] == ["scope", "urgency", "storage", "edge"],
              str([(e["kind"], e.get("anchor")) for e in events("questions")]))
        check("submit is the last event", events("questions")[-1]["kind"] == "submit",
              str([e["kind"] for e in events("questions")]))
        check("deck disables back/skip once submitted",
              browser.js("[document.querySelector('#back').disabled, document.querySelector('#skip').disabled]") == [True, True])

        browser.js("document.querySelector('#revise').click()")
        browser.wait("document.querySelector('.card.top')", label="revised card")
        browser.key("n", "KeyN", 78, "n")
        time.sleep(0.4)
        for _ in range(3):                             # urgency, storage, edge
            browser.js("document.querySelector('#skip').click()")
            time.sleep(0.4)
        browser.wait("document.querySelector('.summary')", label="summary after revision")
        check("revise answers again and submits again",
              wait_events("questions", lambda ev: len([e for e in ev if e["kind"] == "submit"]) == 2),
              str([e["kind"] for e in events("questions")]))
        transcript = cli("transcript", "questions").stdout
        check("transcript shows the skipped card", "(skipped)" in transcript, transcript)

        # -- doc -----------------------------------------------------------
        browser.navigate(f"{base}/app/questions")
        browser.wait("document.querySelector('.block')", label="questions page")
        cli("new", "explainer", "--template", "explainer")
        browser.navigate(f"{base}/app/explainer")
        browser.wait("document.querySelector('.prose h2 .annot')", label="doc headings")
        time.sleep(1.0)
        check("doc renders a mermaid figure and a table of contents",
              browser.js("!!document.querySelector('.figure svg') && document.querySelectorAll('.toc a').length > 3"))
        browser.js("document.querySelector('.prose h2 .annot').click()")
        browser.wait("!document.getElementById('popover').hidden", label="comment popover")
        browser.type_text("who owns the dead-letter table?")
        browser.js("document.querySelector('#popover form').requestSubmit()")
        time.sleep(0.6)
        comment = [e for e in events("explainer") if e["kind"] == "comment"]
        check("heading comment keeps a slug anchor and the heading text",
              comment and comment[0]["anchor"] == "why-retries-are-needed" and comment[0]["label"],
              str(comment))

        # -- diagram -------------------------------------------------------
        cli("new", "flow", "--template", "flow")
        browser.navigate(f"{base}/app/flow")
        browser.wait("document.querySelector('.diagram svg [id]')", label="diagram svg")
        time.sleep(1.0)
        clicked = browser.js("""(() => {
          const node = [...document.querySelectorAll('.diagram svg [id]')]
            .filter(n => !n.querySelector('[id]') && n.textContent.trim())[0];
          node.dispatchEvent(new MouseEvent('click', {bubbles: true}));
          return node.id;
        })()""")
        browser.wait("!document.getElementById('popover').hidden", label="diagram comment popover")
        browser.type_text("this step needs the original payment method")
        browser.js("document.querySelector('#popover form').requestSubmit()")
        time.sleep(0.6)
        node_comment = [e for e in events("flow") if e["kind"] == "comment"]
        check("diagram node comment carries the node id and label",
              node_comment and node_comment[0]["anchor"] == f"node:{clicked}" and node_comment[0]["label"],
              str(node_comment))
        check("diagram offers a numbered step list", browser.js("document.querySelectorAll('.step').length") > 2)

        # -- live reload ---------------------------------------------------
        with open(os.path.join(apps, "flow", "app.json")) as fh:
            spec = json.load(fh)
        spec["title"] = "flow v2"
        with open(os.path.join(apps, "flow", "app.json"), "w") as fh:
            json.dump(spec, fh, indent=2)
        browser.wait("document.title.includes('v2')", timeout=10, label="live reload")
        check("an agent rewrite live-reloads the open page", browser.js("document.title") == "flow v2")

    finally:
        if browser:
            browser.close()
        server.terminate()
        shutil.rmtree(apps, ignore_errors=True)

    print("FAILED: " + ", ".join(failures) if failures else "all end-to-end checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
