# Encore — Ubuntu / Hyprland / Noctalia

Pinned, accepted baseline: Encore v0.8.0, Hyprland 0.57.2, Noctalia
5.8.0, Wayland, Ubuntu (GDM). The Encore core owns capture, launch and
placement, including late-window reconciliation. The Noctalia adapter only
connects the session lifecycle to Encore; there is no production application
allowlist. This does not change GNOME or existing shortcut definitions.

Upstream: https://github.com/cgranier/encore/releases/tag/v0.8.0

* x86_64 release asset SHA-256:
  `f75a624bfc2f6f3dc90695dda4d8de52733cc82fe5f8f583aef0833ab95eb684`
* extracted Encore binary SHA-256:
  `698cba7baa82238770d74ea562e1699b06b82dbe481cf41788b34c2932d82367`

## Check the accepted installed integration

From this directory:

```sh
python3 -IB test_audit.py
python3 -IB audit.py --audit
```

The audit compares the eight installed entries against the versioned
adapter and deterministic path rendering from the actual Noctalia process
and manifest. It checks the current watcher and reports only the allowlisted
Calibre capture key names and Zed executable availability, not env values.
It does not start/stop services, restore/save layouts, launch apps, alter
config, or require sudo. It is not a replacement for the previous Noctalia
config-layer conflict audit or real reboot acceptance.

The two production files are byte-identical to the accepted adapter in
suite v2.5.6. The original Encore script adaptation retains its MIT notice.
The crash-loop guard in the upstream-derived script uses a stability timer;
the timer is not used to decide when application windows are ready.

## Compatibility and evidence

- 24/24 isolated regression scenarios approved, including explicitly scoped
  simulated/preflight cases. Seven priority apps exercised.
- Separate real reboot checkpoint proved all four requested windows,
  geometry and spatial order before a manually opened extra Chrome.
- Calibre: capture the verified loader keys, preferably scoped to the
  discovered application when safe. Use the application's native continuation
  option if restoring the same book. Never copy the actual library
  environment values or document paths into this repository.
- Zed: where captured executable is `zeditor` but desktop launcher is
  `zed`, verify the CLI equivalence and availability in the actual session.
  Do not install aliases blindly or change the global PATH.
- Title and project input proof do not establish reading position or internal
  project state after reboot.

## Deployment boundary

This is the first, non-mutating versioning step. Do not Stow these files
directly over installed components. The installed manifest and local rollback
receipts are authoritative; never regenerate them to hide a mismatch.

Next: use the audit on the actual machine; only after it passes, package a
clean-install/upgrade/rollback workflow using the pinned upstream binary and
the versioned adapter, guarded by conflict detection and fresh-profile tests.
Updates should select only an explicitly approved release, validate the asset
and extracted executable, test changed behaviors in isolation, and preserve
the current snapshot, activation and rollback data. No automatic live
upgrade or mutating installer is enabled here.

Keep complete regression suite v2.5.6 and local acceptance evidence in private
storage. Do not publish session snapshots, manifest runtime paths, personal
profiles, environment values, activation receipts, or historical logs.
