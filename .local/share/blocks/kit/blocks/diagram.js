// diagram — mermaid plus a numbered step list; both open the comment popover.
import { mermaidSvg, md, annotateSvg } from "../core.js";

const MESSAGE = /^[^:]+(->>|-->>|->|--x|--\)|\.\.>)[^:]*:/;

function steps(mermaidSource) {
  return String(mermaidSource || "").split("\n").map((line) => line.trim())
    .filter((line) => MESSAGE.test(line))
    .map((line) => line.replace(/^[^:]+(->>|-->>|->|--x|--\)|\.\.>)/, "").replace(/^[^:]*:/, "").trim());
}

export async function render(block, host, ctx, blockId) {
  host.innerHTML = `
    <div class="diagram-wrap">
      <div class="diagram"></div>
      <aside class="steps"><div class="toc-title">steps — comment on one</div></aside>
    </div>
    ${block.caption ? `<div class="caption">${md(block.caption)}</div>` : ""}`;

  const canvas = host.querySelector(".diagram");
  canvas.innerHTML = await mermaidSvg(block.mermaid);
  annotateSvg(canvas, ctx, blockId, "node:");

  const list = host.querySelector(".steps");
  steps(block.mermaid).forEach((text, i) => {
    const row = document.createElement("button");
    row.className = "step";
    row.innerHTML = `<span class="num">${i + 1}</span><span></span>`;
    row.lastChild.textContent = text;
    row.addEventListener("click", async () => {
      const ok = await ctx.openComment(blockId, `step-${i + 1}`, text, row.getBoundingClientRect());
      if (ok) row.classList.add("commented");
    });
    list.appendChild(row);
  });
}
