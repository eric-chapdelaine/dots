return {
  -- Leave comments on lines; coding agents read them from
  -- .nvim-agent-comments.json at the repo root.
  {
    'WorldOccupier/nvim-agent-comments',
    config = function()
      local comments = require('nvim-agent-comments')
      comments.setup()
      -- :Comment adds on the cursor line, :'<,'>Comment on a range.
      vim.api.nvim_create_user_command('Comment', function(args)
        comments.add(args.line1, args.line2)
      end, { range = true, desc = 'Add an agent comment' })
    end,
  },
}
