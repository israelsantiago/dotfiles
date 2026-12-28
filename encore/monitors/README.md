# Dynamic monitor policy — accepted v1.1.0

Scope: Hyprland 0.57.2, Noctalia 5.8.0, Encore 0.9.1. This is a manually
invoked, reversible patch for the previously installed Omarchy-on-Ubuntu
monitor helper and personal workspace rules. It is not a generic monitor
installer and it is not called by a dotfiles bootstrap.

## Ownership

- Hyprland owns outputs and persistent workspaces. The five workspace
  rules remain unbound to any specific monitor so they can migrate.
- At config load, the early Lua policy checks DRM connector state and the
  lid. Connected HDMI + closed lid disables the internal panel before
  initial workspace placement. Uncertain state leaves the panel enabled.
- The existing helper reconciles lid and HDMI hotplug events, serializes
  requests, avoids redundant output changes, and checks that HDMI is
  actually active before disabling the panel.
- Startup/hotplug reconciliation does not dispatch workspace moves or focus.
  The existing explicit lid-event behavior is retained.
- Noctalia handles shell/session integration. Encore captures/restores
  windows and geometry dynamically; no production application allowlist
  or change to Encore activation, state, binary or hooks is introduced.
- With two active displays, a temporary sixth workspace is permissible;
  it is not an additional persistent workspace.

The HDMI-A-1 / eDP-1 connectors, positions and personal workspace names
are the accepted local profile, not portable hardware defaults. The
launcher checks the actual version, expected anchors and topology before
applying. The complete machine-local Hyprland configuration is not tracked.

## Use and rollback

The machine already has this policy installed. Pulling this directory
does not require reapplying it.

```sh
zsh gerenciar-monitores-encore-v1.1.0.zsh --status
zsh gerenciar-monitores-encore-v1.1.0.zsh --plan
```

For a matching legacy installation only, `--apply` validates the full Lua
syntax without executing it, syntax-checks the Bash helper, backs both
files up, applies exact reversible edits, reloads the running compositor
and checks the live layout and watcher. It requires the verified HDMI-only,
closed-lid baseline; it rejects unexpected anchors and version drift.
Do not launch another Hyprland instance with the full configuration for
verification (the native verifier was observed executing session commands).
`--rollback` removes only the exact V2 managed edits; `--recover-config`
provides an offline reversal from a TTY without Hyprland IPC. Backups are
private under the user's state directory. Save work before changing outputs.

The versioned launcher is byte-identical to the delivered and accepted
v1.1.0 artifact (SHA-256
`6e32446d724c16e5e658ba5d2437fb1452e9bd5dc0ffb89b34ee4068db3ef75a`).
`helper-original.sh` is the legacy test fixture, not a second production
helper or an installation target.

## Regression checks

Requires Zsh, Python 3, a Lua 5.4/5.3 shared library, Bash, jq, flock,
and coreutils. Run from this directory; no Cargo command, real Hyprland
dispatch or service mutation is performed by these offline checks.

```sh
zsh -n gerenciar-monitores-encore-v1.1.0.zsh
zsh gerenciar-monitores-encore-v1.1.0.zsh --self-test
python3 -IB test_helper.py
python3 -IB test_transaction.py
```

## Acceptance evidence (2026-12-28)

- Encore v0.9.1: 25 isolated candidate scenarios approved before upgrade,
  including simulated/runtime-only cases; these are historical release
  evidence, not reruns after the monitor change.
- Real persistent workspace / book-title reboot:
  `PASS_V091_PERSISTENT_WORKSPACES_AND_BOOK_TITLE`. The user independently
  confirmed the same book and reading position, disappearance of the
  startup workspace 6 in HDMI-only mode and faster workspace availability
  after the monitor change.
- Opening the lid activated both monitors; unplugging HDMI moved all five
  persistent workspaces to the laptop, preserving the four windows.
  Reconnecting HDMI and closing the lid returned all five to HDMI.
  Final status matched the original window classes, workspace membership,
  exact four-window geometry, active workspace and active watcher.
- The intermediate dual-screen sample had inconsistent workspace-monitor
  labels versus window coordinates; exact concurrent multi-output placement
  is not independently certified. Final single-output geometry matched.
- Separate host optimization: socket activation for Docker was validated
  on demand (existing container retained); systemd boot changed from
  42.001 s to 22.089 s. This is not a benchmark of Encore and the Docker
  system-service policy is not installed by this repository.

No raw session snapshots, book paths, environment values, monitor serials,
personal profiles, or runtime logs are committed. The separate local book
content adapter is unchanged by this monitor policy. An audit of the
installed Encore adapter must not be treated as a pass if its stored
manifest differs from the versioned baseline.
