# Encore — Ubuntu / Hyprland / Noctalia

Pinned, accepted baseline: Encore v0.9.1, Hyprland 0.57.2, Noctalia
5.8.0, Wayland, Ubuntu (GDM). The Encore core owns capture, launch and
placement, including late-window reconciliation. The Noctalia adapter only
connects the session lifecycle to Encore; there is no production application
allowlist. This does not change GNOME or existing shortcut definitions.

Upstream: https://github.com/cgranier/encore/releases/tag/v0.9.1

* x86_64 release asset SHA-256:
  `1e0b886a5b77a758a4352ff16e666b9645c2c7ea95657680bc2034ac93f3bd95`
* extracted Encore binary SHA-256:
  `d5c3e9670803b07993181b6062360dc279099e2353931a8edf6722591197b36f`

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
suite v2.5.6, retained unchanged during the v2.6.0 binary-only upgrade. The original Encore script adaptation retains its MIT notice.
The crash-loop guard in the upstream-derived script uses a stability timer;
the timer is not used to decide when application windows are ready.

## Compatibility and evidence

- v0.9.1 / suite v2.6.0: 25/25 candidate scenarios approved (including
  the JSON negative preflight and explicitly scoped simulated/runtime cases);
  all seven priority apps exercised in isolation. 527 offline suite tests passed.
- Real reboot acceptance: `PASS_V091_REAL_REBOOT_NATIVE_FIDELITY`.
  Chrome and Tern were captured at departure and restored with exact geometry,
  workspace and order, no unexpected windows and no IPC errors. The native
  watcher consumed the late-window transaction and corrected the transient
  spatial inversion; final pending state absent.
- The upgrade preserved the live session, hook/configuration bytes and
  activation state. It retains the transactional v0.8.0 rollback locally.
- The earlier v0.8.0 regression baseline (24 scenarios) and operational
  four-window reboot acceptance remain historical evidence, not new
  v0.9.1 results. Book continuation/reading position and Zed project content
  were not exercised in this v0.9.1 reboot. The busy guard was checked without
  an active task; active grouped-tab selection is not certified.
- New native workspace-template scenario passed: dynamic empty target,
  subsequent different target and background final focus. Templates remain
  optional and separate from dynamic last-session restoration.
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

This repository update only records the accepted binary pin and audit; it does not redeploy the adapter. Do not Stow these files
directly over installed components. The installed manifest and local rollback
receipts are authoritative; never regenerate them to hide a mismatch.

Next: use the audit on the actual machine; only after it passes, package a
clean-install/upgrade/rollback workflow using the pinned upstream binary and
the versioned adapter, guarded by conflict detection and fresh-profile tests.
Updates should select only an explicitly approved release, validate the asset
and extracted executable, test changed behaviors in isolation, and preserve
the current snapshot, activation and rollback data. No automatic live
upgrade or mutating installer is enabled here.

Keep complete regression suite v2.6.0 (and prior versions) and local acceptance evidence in private
storage. Do not publish session snapshots, manifest runtime paths, personal
profiles, environment values, activation receipts, or historical logs.

## Accepted dynamic monitor policy

See [the versioned monitor policy v1.1.0](monitors/README.md) for the
approved persistent-workspace, HDMI/laptop fallback and physical hotplug
acceptance. This optional manual patch is separate from the Encore
adapter deployment. The subsequent real book/position acceptance is
recorded there; it does not retroactively extend the original v0.9.1
two-window reboot or certify internal Zed project state.
