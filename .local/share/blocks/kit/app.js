// Shell: load the spec, render its blocks, post user events, follow live edits.
import { renderBlocks } from "./blocks/index.js";

const appId = location.pathname.split("/").filter(Boolean).pop();
const app = document.getElementById("app");
const titleEl = document.getElementById("title");
const stateEl = document.getElementById("state");
const popover = document.getElementById("popover");

export const state = {
  id: appId,
  spec: null,
  answers: new Map(),        // "block|anchor" -> value, mirrored from the event log
  comments: 0,
  submitted: false,
};
window.blocksState = state;  // handy in a console, and for the e2e tests

// -- events --------------------------------------------------------------
// One promise chain: submit must never overtake the answers before it.
let chain = Promise.resolve();

export function post(event) {
  chain = chain.then(async () => {
    const res = await fetch(`/api/apps/${appId}/events`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...event, app: appId }),
    });
    return res.ok;
  });
  return chain;
}

function setSubmitted() {
  state.submitted = true;
  stateEl.textContent = "submitted";
  stateEl.className = "pill ok";
}

// -- comments ------------------------------------------------------------

let pending = null;          // {block, anchor, label, resolve}

function settle(ok) {
  if (pending) pending.resolve(ok);
  pending = null;
}

export function openComment(block, anchor, label, rect) {
  settle(false);
  const promise = new Promise((resolve) => { pending = { block, anchor, label, resolve }; });
  document.getElementById("quote").textContent = label ? `“${label}”` : `on ${anchor}`;
  document.getElementById("anchor-name").textContent = `${block} · ${anchor}`;
  document.getElementById("note").value = "";
  popover.hidden = false;
  const width = 340;
  popover.style.left = `${Math.min(Math.max(8, rect ? rect.left : 40), window.innerWidth - width - 8)}px`;
  popover.style.top = `${Math.max(8, Math.min((rect ? rect.bottom : 80) + 8, window.innerHeight - 210))}px`;
  document.getElementById("note").focus();
  return promise;
}

document.getElementById("cancel").addEventListener("click", () => {
  popover.hidden = true;
  settle(false);
});

document.getElementById("note").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
    event.preventDefault();
    popover.querySelector("form").requestSubmit();
  }
});

popover.querySelector("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = document.getElementById("note").value.trim();
  if (!text || !pending) return;
  const { block, anchor, label } = pending;
  await post({ kind: "comment", block, anchor, label, text });
  popover.hidden = true;
  settle(true);
  state.comments += 1;
  stateEl.textContent = `${state.comments} comment${state.comments === 1 ? "" : "s"}`;
});

// -- render --------------------------------------------------------------

const ctx = {
  post,
  submitted: false,
  openComment,
  answersFor(block) {
    const out = {};
    for (const [key, value] of state.answers) {
      const [b, a] = key.split("|");
      if (b === block) out[a] = value;
    }
    return out;
  },
  remember(block, anchor, value) {
    state.answers.set(`${block}|${anchor}`, value);
  },
  submit() {
    if (ctx.submitted) return;
    ctx.submitted = true;
    post({ kind: "submit" });
    setSubmitted();
  },
};

async function load() {
  const res = await fetch(`/api/apps/${appId}`);
  if (!res.ok) throw new Error(`no app ${appId}`);
  const { spec, version } = await res.json();
  state.spec = spec;
  state.version = version;
  titleEl.textContent = spec.title || appId;
  document.title = spec.title || appId;
  app.innerHTML = "";
  await renderBlocks(spec, app, ctx);

  const { events } = await (await fetch(`/api/apps/${appId}/events`)).json();
  for (const event of events) {
    if (event.kind === "answer") state.answers.set(`${event.block}|${event.anchor}`, event.value);
    if (event.kind === "comment") state.comments += 1;
    if (event.kind === "submit") { ctx.submitted = true; }
  }
  if (ctx.submitted) setSubmitted();
  else if (state.comments) stateEl.textContent = `${state.comments} comment${state.comments === 1 ? "" : "s"}`;
  else stateEl.textContent = "open";
}

function follow() {
  const source = new EventSource(`/api/apps/${appId}/live`);
  // The baseline is the version we rendered, not the server's at connect time:
  // a rewrite between our fetch and the SSE connect would otherwise be lost.
  source.onopen = async () => {
    const { version } = await (await fetch(`/api/apps/${appId}`)).json();
    if (version !== state.version) await load();
  };
  source.onmessage = async (msg) => {
    const data = JSON.parse(msg.data || "{}");
    if (data.type === "spec" && data.version !== state.version) {
      await load();                       // the agent rewrote app.json
      stateEl.textContent = "updated";
    }
  };
}

load().then(follow).catch((error) => {
  app.innerHTML = `<pre class="error">${String(error)}</pre>`;
});

if (window.mermaid) {
  mermaid.initialize({ startOnLoad: false, theme: "dark", securityLevel: "loose",
                       fontFamily: "inherit", flowchart: { htmlLabels: true } });
}
