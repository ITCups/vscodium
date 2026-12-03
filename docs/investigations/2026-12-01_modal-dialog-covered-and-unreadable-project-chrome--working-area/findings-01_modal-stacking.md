# Native modal stacking

Parent: [Investigation](README.md).

The owner screenshot is sufficient reproduction. `MultiplexerWindow.layout` expands the active runtime to the whole native window, then appends compact neighbor views and promoted surfaces above it. The trust dialog is HTML in the active workbench, not an OS modal, so CSS z-index cannot place it above those sibling native views.

Trace `IDialogService.onWillShowDialog` / `onDidShowDialog`: they correspond to queue additions/removals, not a single non-nested lifetime. Track outstanding dialogs safely. Quick-input overlays have the same native boundary and should use equivalent ownership rather than a trust-specific special case. Unknown/cross-window senders must not change another shell's stacking. Closing/crashing/reloading an owner must release its overlay reservation; ordinary layout resumes after the last overlay closes. No native window activation/focus call is authorized by the repair.

Repair: renderer queue/Quick Pick tracking sends a sender-bound native overlay reservation. The native shell serves owners in insertion order, expands the current owner, hides sibling project/promoted views, and restores normal presentation on release. Lifecycle release covers crash, navigation, reload, close and tile removal. Overlay state suppresses chrome measurements/navigation; background tile controls are hidden.

Verification: `_review/working-area-visible-regressions/runs/e5b88d7d-fd94-4649-bf7e-76b0200d13fd/{result,cleanup}.json` records zero native lifecycle test failures, real terminal trust Cancel fully inside a 1200×800 renderer and DOM-hittable, native owner last/sole visible view, exact geometry restoration, and equivalent real Quick Pick behavior. `trust-dialog.png` was inspected. Normal quit exits 0; private desktop was never switched, Job closed, protocol unchanged. These are native view and renderer observations, not physical-desktop compositor/IME/pointer proof.
