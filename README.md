# Personal dotfiles

Public, version-controlled user configuration. The global `justfile` is the
single source of truth for command shortcuts. One POSIX Shell dispatcher plus
generated symlinks in `~/.local/bin` expose recipes as real executables to
terminals, shells, IDEs and scripts that inherit the user PATH.

## Structure

```text
.config/just/justfile                 # only shortcut definitions
.config/just/zsh-bootstrap.zsh        # removes alias shadowing; defines no commands
.config/hypr/dotfiles-path.lua        # Hyprland 0.57 PATH module
.config/environment.d/60-dotfiles-path.conf
bin/dotfiles-just-dispatch            # generic POSIX dispatcher
scripts/sync-just-shims.sh            # links generated from just --summary
```

## Install / update

The machine-local bootstrap installs symlinks and session integration from this
repository. After changing recipes, run:

```sh
sh scripts/sync-just-shims.sh --apply --allow-system-ctr-shadow
```

The `ctr` shortcut intentionally maps to `cargo test --release` and therefore
shadows `/usr/bin/ctr` in this user's PATH. The original containerd binary is
still available explicitly as `/usr/bin/ctr`.

## Session PATH

Hyprland 0.57 loads the generic Lua module through a small managed `dofile`
block in the machine-local `hyprland.lua`. The full personal Hyprland config is
not stored here. `environment.d` configures the systemd user manager. Existing
processes retain their old environment; log out and back in to refresh the full
graphical session.

## Safety

Cargo recipes are definitions only. Installing, auditing and testing this
configuration never runs `cargo build`, `cargo check`, `cargo test`,
`cargo clippy` or `cargo fmt`.
Never commit credentials, tokens, SSH keys, `.env` files, browser profiles,
project build outputs or machine-specific secrets.

## Encore session management

See [the pinned Ubuntu/Hyprland/Noctalia adapter and read-only audit](encore/README.md).
