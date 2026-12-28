## CodeGraph (macOS)

CodeGraph builds a local symbol and call graph for a repository. It is installed on this Mac and exposed to Pi as the `codegraph_explore` tool.

Use it for structural questions across files: how a flow runs end to end, who calls a symbol, what breaks if a symbol changes, framework route wiring, dynamic dispatch, and mixed Swift/Objective-C or React Native flows. Name the symbol or file in the query when you know it; one call returns the source, call paths, and blast radius.

Run `codegraph init --local-only --yes` once in a repository before first use. The MCP server keeps the index synced while you edit.

Skip it for small repos or single-file work, known-name lookups, directory surveys, reverse-import lists, exact caller counts, fuzzy semantic searches, and bug hunts or edits where you will read the file anyway. `rg` and direct reads are cheaper there. Its answers are dense and stay in context, so read the file before editing or reviewing it, and verify structural claims against the source when they drive a change.
