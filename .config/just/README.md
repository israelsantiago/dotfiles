# Global Just command catalogue

`justfile` is the single source of shortcut definitions. The POSIX dispatcher
and symlinks in `~/.local/bin` expose every public recipe as a normal executable
for Zsh, Bash, Fish, terminals, IDEs and scripts that inherit the user PATH.

The Zsh bootstrap only removes aliases that would shadow a managed executable;
it does not define command aliases or duplicate the recipe catalogue.

## Commands

- Rust: `cb`, `cbr`, `ck`, `ct`, `ctr`, `cf`, `cfc`, `cl`.
- Git: `gst`, `gd`, `gds`, `gl` (existing `git pull` meaning), `glog`.
- Just: `jl`.

`ctr` intentionally takes precedence over `/usr/bin/ctr` in the user's PATH.
The original containerd command remains intact at `/usr/bin/ctr`.

## Working directory and arguments

`set no-cd` keeps recipes in the directory from which they are invoked.
The dispatcher forwards arguments to Just. A recipe must declare parameters
before it accepts additional arguments.

## PATH integration

- Hyprland 0.57+: `.config/hypr/dotfiles-path.lua` uses `hl.env()` before
  compositor initialization. Hyprland imports PATH into systemd/D-Bus
  activation environments unless its systemd variable integration is disabled.
- `environment.d/60-dotfiles-path.conf` makes `~/.local/bin` available to
  systemd user services on future user-manager starts.
- `.config/just/zsh-bootstrap.zsh` is compatibility cleanup only; no aliases
  are defined there.

Never commit tokens, credentials, private keys, `.env` files or machine-specific
configuration. The full `hyprland.lua` remains machine-local; only the generic
PATH module is versioned here.
