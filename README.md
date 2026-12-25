# Personal dotfiles

Version-controlled configuration for the Ubuntu desktop and development
shell. This initial setup manages only the global `just` command catalogue and
its Zsh integration; it does not take ownership of the rest of `.zshrc`,
Hyprland, Noctalia, Tern or project-specific Rust configuration.

## Layout

```text
.config/just/justfile
.config/just/zsh-integration.zsh
.config/just/README.md
```

The files are linked from this repository into `$XDG_CONFIG_HOME/just`.

## Global shortcuts

- `cb`, `cbr`, `ck`, `ct`, `ctr`, `cf`, `cfc`, `cl`: Rust/Cargo.
- `gst`, `gd`, `gds`, `gl`: Git.
- `jl`: list global just recipes.

The Zsh integration does not override names already in use by the shell.
Use `just --global-justfile RECIPE` for any name skipped due to a collision.

## Edit and validate

Edit `.config/just/justfile`, then validate it:

```sh
just --justfile .config/just/justfile --summary
just --justfile .config/just/justfile --fmt --check
```

Refresh aliases in an open interactive Zsh:

```zsh
just_aliases_refresh
```

## GitHub backup

This repository is intended to be public and contains generic command shortcuts and Zsh integration.
Review the tracked files and commit author metadata before publishing.
Never commit credentials, tokens, SSH keys, `.env` files, browser profiles,
project build outputs or machine-specific secrets.
