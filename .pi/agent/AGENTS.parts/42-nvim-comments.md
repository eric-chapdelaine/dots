## My Neovim comments

I review PR drafts and documents in Neovim with the `nvim-agent-comments` plugin. Each comment
is stored in `.nvim-agent-comments.json` at the Git root and points at a file and a line range.
In Neovim I add one with `:Comment`, or `:'<,'>Comment` over a selection.

When I say "address my comments", "handle my comments", "what did my comments say", or ask
about a question I left on a file, I mean those records for the file(s) we are discussing. It is
not a GitHub review, and there is nothing for me to paste: read the store, make the change or
answer the question, and reply inside the comment.

- Reply in the comment itself by appending to its `replies` array. I read replies as new lines
  under the comment, so write them with the `communicate` skill: the answer first, plain
  language, naming the line and symbol you acted on.
- Never edit a comment body, delete a comment, or re-anchor one unless I ask.
- Procedure, anchor resolution and stale comments: the `nvim-comments` skill.
