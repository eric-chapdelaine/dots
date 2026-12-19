// deck — one question per card: swipe, click, or keys. Each answer is posted
// as {kind: "answer", block, anchor: card.id, value}, and finishing posts
// {kind: "submit"} so `blocks wait` can wake up.
import { escapeHtml, mdInline } from "../core.js";

export function render(block, host, ctx, blockId) {
  const cards = block.cards || [];
  const answered = ctx.answersFor(blockId);          // resume an existing session
  let index = cards.findIndex((card) => !(card.id in answered));
  if (index === -1) index = cards.length;
  const seen = [];
  let finished = false;

  host.innerHTML = `
    <div class="deck-head">
      <div class="progress"><i></i></div>
      <div class="counter"></div>
    </div>
    <div class="stack"></div>
    <div class="deck-foot">
      <button class="ghost" id="back" type="button">← back</button>
      <button class="ghost" id="skip" type="button">skip</button>
      <span class="keys">keys: y / n · 1-5 · enter</span>
    </div>`;

  const stack = host.querySelector(".stack");
  const bar = host.querySelector(".progress i");
  const counter = host.querySelector(".counter");
  const back = host.querySelector("#back");
  const skip = host.querySelector("#skip");

  function paint() {
    bar.style.width = `${(Math.min(index, cards.length) / Math.max(cards.length, 1)) * 100}%`;
    counter.textContent = `${Math.min(index + (index < cards.length ? 1 : 0), cards.length)} / ${cards.length}`;
    back.disabled = finished || index === 0;
    skip.disabled = finished;
  }

  function finish() {
    if (finished) return;
    finished = true;
    ctx.submit();
    stack.innerHTML = `<div class="card summary">
      <div class="done-mark">done</div>
      <h3>${cards.length} answered</h3>
      <ul>${seen.map((row) => `<li><b>${escapeHtml(row.q)}</b><span>${escapeHtml(row.a)}</span></li>`).join("")}</ul>
      <p class="hint">the agent has the answers; this page can be closed.</p>
      <button class="ghost" id="revise" type="button">revise answers</button></div>`;
    stack.querySelector("#revise").addEventListener("click", revise);
    paint();
  }

  function revise() {
    finished = false;
    ctx.submitted = false;                            // a revision submits again
    index = 0;
    seen.length = 0;
    document.removeEventListener("keyup", onKey);
    document.addEventListener("keyup", onKey);
    show();
  }

  function answer(card, value, shown) {
    ctx.post({ kind: "answer", block: blockId, anchor: card.id, value, label: card.q });
    ctx.remember(blockId, card.id, value);
    seen.push({ q: card.q, a: shown });
    index += 1;
    if (index >= cards.length) finish(); else show();
    paint();
  }

  function controls(card) {
    const kind = card.answer || "yesno";
    const max = card.max || 5;
    if (kind === "yesno") {
      return `<div class="answers">
        <button class="big no" data-v="false" type="button">no</button>
        <button class="big yes" data-v="true" type="button">yes</button></div>`;
    }
    if (kind === "rating") {
      return `<div class="answers rating">${Array.from({ length: max }, (_, i) =>
        `<button class="rate" data-v="${i + 1}" type="button">${i + 1}</button>`).join("")}</div>
        <div class="scale"><span>low</span><span>high</span></div>`;
    }
    if (kind === "choice") {
      return `<div class="answers choice">${(card.options || []).map((option, i) =>
        `<button data-v="${escapeHtml(option)}" type="button"><kbd>${i + 1}</kbd>${escapeHtml(option)}</button>`).join("")}</div>`;
    }
    return `<div class="answers text"><textarea rows="3" placeholder="${escapeHtml(card.hint || "type your answer")}"></textarea>
      <button class="primary" data-send type="button">send</button></div>`;
  }

  function show() {
    if (index >= cards.length) return finish();
    const card = cards[index];
    stack.innerHTML = "";
    const el = document.createElement("article");
    el.className = "card top";
    el.innerHTML = `
      <div class="q">${mdInline(card.q)}</div>
      ${card.hint ? `<div class="hint">${mdInline(card.hint)}</div>` : ""}
      ${controls(card)}`;
    stack.appendChild(el);

    el.querySelectorAll("button[data-v]").forEach((button) => {
      button.addEventListener("click", () => {
        const raw = button.dataset.v;
        const value = raw === "true" ? true : raw === "false" ? false : raw;
        answer(card, value, raw === "true" ? "yes" : raw === "false" ? "no" : raw);
      });
    });

    const send = el.querySelector("[data-send]");
    if (send) {
      const area = el.querySelector("textarea");
      area.focus();
      const commit = () => {
        const text = area.value.trim();
        if (text) answer(card, text, text);
      };
      send.addEventListener("click", commit);
      area.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.shiftKey) {
          event.preventDefault();
          commit();
        }
        event.stopPropagation();
      });
    }
    if ((card.answer || "yesno") === "yesno") dragToAnswer(el, card);
    paint();
  }

  // Drag is a shortcut, not the only way: the buttons and keys stay.
  function dragToAnswer(el, card) {
    let startX = 0, dx = 0, dragging = false;
    el.addEventListener("pointerdown", (event) => {
      if (event.target.closest("button, textarea")) return;
      dragging = true;
      startX = event.clientX;
      el.setPointerCapture(event.pointerId);
    });
    el.addEventListener("pointermove", (event) => {
      if (!dragging) return;
      dx = event.clientX - startX;
      el.style.transform = `translateX(${dx}px) rotate(${dx / 22}deg)`;
      el.classList.toggle("lean-yes", dx > 60);
      el.classList.toggle("lean-no", dx < -60);
    });
    const release = () => {
      if (!dragging) return;
      dragging = false;
      if (Math.abs(dx) > 110) {
        const value = dx > 0;
        el.style.transform = `translateX(${dx > 0 ? 700 : -700}px) rotate(${dx / 10}deg)`;
        setTimeout(() => answer(card, value, value ? "yes" : "no"), 140);
      } else {
        el.style.transform = "";
        el.classList.remove("lean-yes", "lean-no");
      }
      dx = 0;
    };
    el.addEventListener("pointerup", release);
    el.addEventListener("pointercancel", release);
  }

  // keyup, not keydown: answering on keydown moves focus to the next card, and
  // that key's `char` event then lands in the new textarea ("1duplicate…").
  function onKey(event) {
    if (finished || ["TEXTAREA", "INPUT"].includes(event.target.tagName)) return;
    const card = cards[index];
    if (!card) return;
    const kind = card.answer || "yesno";
    const max = card.max || 5;
    let handled = false;
    if (kind === "yesno" && (event.key === "y" || event.key === "n")) {
      const value = event.key === "y";
      answer(card, value, value ? "yes" : "no");
      handled = true;
    } else if (kind === "rating" && /^[1-9]$/.test(event.key) && +event.key <= max) {
      answer(card, +event.key, event.key);
      handled = true;
    } else if (kind === "choice" && /^[1-9]$/.test(event.key)) {
      const option = (card.options || [])[+event.key - 1];
      if (option) { answer(card, option, option); handled = true; }
    }
    if (handled) event.preventDefault();             // don't scroll the page
  }

  back.addEventListener("click", () => {
    if (finished || index === 0) return;
    index -= 1;
    seen.pop();
    show();
  });
  skip.addEventListener("click", () => {
    if (finished) return;
    const card = cards[index];
    if (card) answer(card, null, "(skipped)");
  });
  document.addEventListener("keyup", onKey);
  if (index >= cards.length) finish(); else show();
}
