# Fix and rollout

Parent: [Investigation](README.md).

| Target | Affected | Fixed | Verified |
|---|---|---|---|
| Nested native source | yes | yes | compile-client; native overlay tests zero failures; real trust/Quick Pick and dark/light/high-contrast resolved chrome checks |
| Isolated compiled fixture | yes | yes | `e5b88d7d` actual dialog PNG, hit-test, native owner/restore checks; normal quit exit 0 |
| Working Area installation | yes | yes | Installed package smoke `521afa6c`: five projects, native terminal, normal quit exit 0; existing portable data/extensions preserved |
| Owner's running older Multiplexer windows | yes | no | Deliberately untouched; corrected build is available through the existing Working Area Start Menu shortcut |

Main owns investigation, fixtures, integrated compile, outer patch/docs, review and delivery. Bounded workers may edit only their explicitly assigned native-overlay or chrome files, without launches/builds/tests/formatters/commits. Capture changes in the existing baseline-relative feature patch, preserving unrelated nested edits. Final packaging/install must respect the running-instance boundary, not repeat the prior blanket completion claim.

Patch transport: 145 owned files, 887249 bytes, LF SHA256 `4358e12e39640b50a798937496b312714627d1c241678be47b45f14c1c0fa8c5`. Only the five already-owned added source files were replaced and the native-overlay regression test was added; unrelated nested edits remain outside the patch.

Packaging: `_review/working-area-integration-smoke/package-runs/f2c05224-975e-4f00-a5df-c4417204a324/result.json`: `vscode-win32-x64-min-packing` exited 0 on an unswitched private desktop; Job closed, protocol unchanged. Updated only the inactive Working Area installation, preserving its portable profile/extensions and existing shortcut/protocol path; no owner window was closed/reloaded/focused.

Independent completion registration rejected its source path as unsafe/private, so no native completion-audit pass is claimed. Independent `OverlaySafetyReview` inspected the six assigned source/test paths and prior patch: no concrete correctness, regression or security findings. It inspected the actual trust-dialog capture; it performed no launches or checks.

Installed acceptance: `_review/working-area-integration-smoke/packaged-runs/521afa6c-a779-49f2-9777-e6f209443971/{result,cleanup}.json` passes five owned projects, packaged workbench/extension host, Hub VSIX and native terminal; quit exits 0, private desktop never switched, protocol unchanged. This shipping smoke disables trust; the actual trust-enabled dialog proof is the separate compiled UI fixture above, not inferred from shipping smoke.

Rollback: `artifacts/installed-fix.json` names the intact previous installation directory. With Working Area inactive, rename the updated directory aside and restore that backup to the original path. Preserve any subsequent profile changes before rollback. No remote push/deployment was performed. Owner acceptance remains pending; existing older windows need not be closed merely to try the corrected separate Working Area installation.
