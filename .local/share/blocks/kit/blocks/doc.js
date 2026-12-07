// doc — a multi-modal explanation: markdown, mermaid, <details>, tables, code,
// an auto table of contents, and two ways to leave a comment.
import { mermaidSvg, md, slug, splitMermaid, annotateSvg, selectionBubble } from "../core.js";

export async function render(block, host, ctx, blockId) {
  host.innerHTML = `<div class="doc"><nav class="toc"><div class="toc-title">contents</div></nav>
    <article class="prose"></article></div>`;
  const article = host.querySelector(".prose");
  const toc = host.querySelector(".toc");

  for (const chunk of splitMermaid(block.markdown)) {
    if (chunk.kind === "md") {
      article.insertAdjacentHTML("beforeend", md(chunk.body));
      continue;
    }
    const figure = document.createElement("figure");
    figure.className = "figure";
    figure.innerHTML = await mermaidSvg(chunk.body);
    article.appendChild(figure);
    annotateSvg(figure, ctx, blockId, "fig:");
  }

  // heading ids (also the comment anchors), the TOC, and a + on each heading
  article.querySelectorAll("h2, h3").forEach((heading, i) => {
    const text = heading.textContent.trim();
    const id = heading.id || slug(text) || `h${i + 1}`;
    heading.id = id;
    const plus = document.createElement("button");
    plus.className = "annot";
    plus.title = "comment on this section";
    plus.textContent = "+";
    plus.addEventListener("click", async () => {
      const ok = await ctx.openComment(blockId, id, text, heading.getBoundingClientRect());
      if (ok) plus.classList.add("sent");
    });
    heading.appendChild(plus);
    const link = document.createElement("a");
    link.href = `#${id}`;
    link.textContent = text;
    link.className = heading.tagName === "H2" ? "toc-h2" : "toc-h3";
    toc.appendChild(link);
  });

  selectionBubble(article, ctx, blockId);
}
