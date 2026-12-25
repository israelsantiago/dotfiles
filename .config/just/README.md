# Global just shortcuts

This folder is versioned in the personal `dotfiles` repository and linked to
`$XDG_CONFIG_HOME/just` (normally `~/.config/just`).

- `justfile`: global recipes, exposed as direct Zsh commands when names do not
  conflict with existing shell aliases, functions, commands, builtins or
  reserved words.
- `zsh-integration.zsh`: generates and refreshes those aliases.

Examples:

```zsh
cb   # cargo build
ct   # cargo test
cl   # cargo clippy
gs   # git status --short --branch
jl   # list global just recipes
```

After editing the justfile in an already-open interactive shell, run:

```zsh
just_aliases_refresh
```

A colliding name is deliberately not overridden. It remains available using
`just --global-justfile RECIPE`.

Project-specific commands and workflows belong in the project's own
`justfile`, committed with that project. Never commit secrets, tokens, private
keys, `.env` files or machine-specific paths.
