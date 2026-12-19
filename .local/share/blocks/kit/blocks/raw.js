// raw — the escape hatch. Any element with data-comment="anchor" opens the
// comment popover, so hand-written HTML still reaches the agent.
export function render(block, host, ctx, blockId) {
  host.innerHTML = block.html || "";
  host.querySelectorAll("[data-comment]").forEach((node) => {
    node.style.cursor = "pointer";
    node.addEventListener("click", () => ctx.openComment(
      blockId, node.dataset.comment, (node.textContent || "").trim().slice(0, 70),
      node.getBoundingClientRect()));
  });
}
