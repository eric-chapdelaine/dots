// The block registry. To add a block: write <name>.js exporting render(),
// import it here, add one line to REGISTRY, add a schema in schema.py.
import * as note from "./note.js";
import * as deck from "./deck.js";
import * as doc from "./doc.js";
import * as diagram from "./diagram.js";
import * as raw from "./raw.js";

export const REGISTRY = { note, deck, doc, diagram, raw };

export async function renderBlocks(spec, root, ctx) {
  for (const [i, block] of (spec.blocks || []).entries()) {
    const id = block.id || `${block.type}-${i}`;
    const host = document.createElement("section");
    host.className = `block block-${block.type}`;
    host.dataset.block = id;
    root.appendChild(host);
    const module = REGISTRY[block.type];
    if (!module) {
      host.innerHTML = `<pre class="error">unknown block type: ${block.type}</pre>`;
      continue;
    }
    await module.render(block, host, ctx, id);
  }
}
