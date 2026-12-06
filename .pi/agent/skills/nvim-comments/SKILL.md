---
name: nvim-comments
description: Read and answer Eric's Neovim comments (nvim-agent-comments plugin, .nvim-agent-comments.json at the Git root) when he says "address my comments" or asks about a note he left on a file. Use for self-reviewing a PR draft or a document we wrote together.
---

# Skill: nvim-comments

## Purpose

Eric leaves short comments on lines in Neovim instead of opening GitHub review comments. The
comments are JSON, anchored to a file and line range, and answered in place.

## Find the comments

The store is `.nvim-agent-comments.json` at the Git repository or worktree root, and it covers
the whole repository. Read it. If it does not exist, say the project has no saved comments; do
not assume the plugin is broken.

The top-level object has `version` and `comments`. Select records whose `path` matches the
project-relative POSIX path of the file in question (no leading `./`). With no file in question,
use every record.

## Resolve an anchor

`start_line`, `end_line` and `context_start_offset` are where the comment was when Eric saved
it; the file may have moved since.

```text
for each comment
  read comment.path from the repository root
  find every exact occurrence of comment.context (complete lines, whitespace included)
  if there is exactly one match
    resolved_start = match_start + context_start_offset
    resolved_end = resolved_start + (end_line - start_line)
  else
    mark the comment stale
```

Line numbers are one-based, `context_start_offset` zero-based. A stored `status` of `anchored`
(or `resolved` in older stores) only means it matched when saved; it is not "handled".

If there is no match, or several, do not guess: report the comment's id, path, original range
and body, and say it is stale. Eric re-anchors it himself with `:NvimAgentCommentsReanchor`.

## Act on a comment

1. Read the resolved range and the surrounding code or prose.
2. Interpret the body there: a request means make it, a question means answer it.
3. Run the relevant tests after a code change.
4. Reply in the store (below).
5. Report each comment's id, resolved location and outcome.

Do not modify comment bodies, delete comments, or re-anchor them. Appending a reply is the only
edit to the store.

## Reply in the comment

Append one object to the comment's `replies` array, creating the array when absent, and write
the file atomically (temp file in the same directory, then rename). Keep every other field as
it was. Do not invent `created_at`; include it only when the time is already known.

```json
{ "replies": [ { "body": "Renamed `fetch_user` to `load_user` at line 21 and updated both call sites. `make test` passes." } ] }
```

Write the body with the `communicate` skill: the answer in the first sentence, plain language,
the line and symbol you touched, and what you verified. Two or three sentences is usually
right; Neovim wraps replies under the comment. Do not append a reply for work that failed or is
still incomplete.

## Behind the plugin

`:NvimAgentCommentsRetrieve [path]` prints the project's comments as JSON in Neovim, and
`:help nvim-agent-comments` lists the commands. Adding, editing, deleting and re-anchoring are
Eric's actions, not yours.
