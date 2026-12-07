// note — a line of the agent's voice. Markdown, no interaction.
import { md } from "../core.js";

export function render(block, host) {
  host.innerHTML = `<div class="note">${md(block.text)}</div>`;
}
