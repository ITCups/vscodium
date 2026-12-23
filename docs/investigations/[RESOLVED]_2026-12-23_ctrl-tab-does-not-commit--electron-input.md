# Ctrl+Tab does not commit in the isolated desktop run

2026-12-23 · Windows development Electron, two projects, patch 94. No installed copy or live system changed. Receipts under `_review/working-area-ctrl-tab/`.

## Evidence and bounded reset

| Assumption | Experiment and distinction | Observation and next gate |
|---|---|---|
| Tab-down plus synthetic Ctrl-up suffices | `smoke-02fd6ef3/result.json`, expect next then release | Correct mixed history and row request, native observer sees only Tab-down. No commit. |
| Missing modifier-down or input timing | `smoke-76a72b33/result.json`, explicit Ctrl-down and separated release | Both downs observed, neither up. Renderer sees Control-down. No release before test teardown. Do not tune delays. |
| Native cancellation suppresses key-up | `keys/synthetic.json` and `keys/keys.json`: Electron injection and Win32 messages with cancellation toggled | Both routes delivered Tab-up and Ctrl-up only without cancelling Tab-down. The Windows message hook still saw the releases; the loss was inside Chromium. |

## Resolution

Observe the gesture in Electron without cancelling raw Tab-down. Consume the shortcut in the project or promoted document's capture phase and suppress duplicate browser command forwarding. A second issue during promotion was transient focus on the source terminal while the destination was mounting; ignore that fallback selection.

`smoke-8fbc2e19/result.json` verified Ctrl-up, quick taps, reverse, Escape, browser and promoted round trips, including the previous Ports visit. `main-7d0cf669/narrow.png` verified the inset focus outline at the scrolling edge. See the [completed plan](../plans/[COMPLETED]_2026-12-23_working-area-ctrl-tab/README.md).
