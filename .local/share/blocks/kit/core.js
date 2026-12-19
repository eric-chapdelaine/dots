// Shared kit helpers. Blocks use these; nothing here knows about a specific block.

export const md = (text) => marked.parse(text || "");
export const mdInline = (text) => marked.parseInline(text || "");

export function escapeHtml(text) {
  return String(text ?? "").replace(/[&<>"]/g, (ch) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
}

export function slug(text) {
  return String(text || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60);
}

// -- mermaid -------------------------------------------------------------

let seq = 0;

export async function mermaidSvg(code) {
  const { svg } = await mermaid.render(`m${++seq}`, code);
  return svg;
}

export function labelOf(element) {
  const text = (element.textContent || "").replace(/\s+/g, " ").trim();
  return text.length > 70 ? text.slice(0, 69) + "…" : text;
}

// Make every leaf element with an id inside a diagram clickable, so a click
// lands on a participant, a message or a note and comments carry that id.
export function annotateSvg(svgElement, ctx, blockId, prefix = "") {
  svgElement.querySelectorAll("[id]").forEach((node) => {
    if (node.tagName === "svg" || node.querySelector("[id]")) return;
    node.classList.add("hot");
    node.addEventListener("click", async (event) => {
      event.stopPropagation();
      const ok = await ctx.openComment(blockId, prefix + node.id, labelOf(node), node.getBoundingClientRect());
      if (ok) node.classList.add("commented");
    });
  });
}

// ```mermaid fences are rendered as SVG; everything else stays markdown.
export function splitMermaid(markdown) {
  const chunks = [];
  let text = [];
  let diagram = null;
  for (const line of String(markdown || "").split("\n")) {
    if (!diagram && /^```mermaid\s*$/.test(line)) {
      if (text.length) chunks.push({ kind: "md", body: text.join("\n") });
      text = [];
      diagram = [];
    } else if (diagram && /^```\s*$/.test(line)) {
      chunks.push({ kind: "mermaid", body: diagram.join("\n") });
      diagram = null;
    } else if (diagram) {
      diagram.push(line);
    } else {
      text.push(line);
    }
  }
  if (diagram) chunks.push({ kind: "mermaid", body: diagram.join("\n") });
  if (text.length) chunks.push({ kind: "md", body: text.join("\n") });
  return chunks;
}

// -- "comment on this" for any selected passage --------------------------

let bubble = null;

export function selectionBubble(article, ctx, blockId) {
  if (!bubble) {
    bubble = document.createElement("button");
    bubble.className = "selection-note";
    bubble.textContent = "comment on this";
    bubble.hidden = true;
    document.body.appendChild(bubble);
    document.addEventListener("mousedown", (event) => {
      if (event.target !== bubble) bubble.hidden = true;
    });
  }
  article.addEventListener("mouseup", () => {
    const selection = window.getSelection();
    const text = selection ? selection.toString().trim() : "";
    if (text.length < 4 || !selection.anchorNode || !article.contains(selection.anchorNode)) {
      bubble.hidden = true;
      return;
    }
    const rect = selection.getRangeAt(0).getBoundingClientRect();
    bubble.hidden = false;
    bubble.style.left = `${Math.max(8, rect.left)}px`;
    bubble.style.top = `${rect.bottom + 6}px`;
    bubble.onclick = async () => {
      bubble.hidden = true;
      await ctx.openComment(blockId, `text:${slug(text).slice(0, 40)}`, `“${text.slice(0, 120)}”`, rect);
    };
  });
}
