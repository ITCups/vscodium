# Project header covers the window menu

Reported 2026-12-23: the machine/project capsule and header paint across the first row of the Terminal dropdown. Check both rendered pixels and pointer targeting in a single-project Working Area.

## Reproduction

Installed Windows Multiplexer 1.143.17976, clean profile, extensions disabled, classic menu, command center off, default zoom, 1200 × 800. Open one local project with `--project-multiplexer` and click the window's **Terminal** menu with the project header beneath the dropdown. Reproduced in three isolated launches, including one running OMP 19.7.5.

The header obscured **New Terminal** but left **Split Terminal** readable. The first item's rectangle was x=296–621, y=30.5–54.5. At y=42.5, hit tests at x≈351, 458 and 599 returned the header, project name or header controls ahead of the menu. Local screenshot: `_review/stall-cvu1e3av/menu.png`.

## Cause and fix criteria

`patches/90-project-multiplexer.patch` places `.native-multiplexer` at z-index 2530; `vs/base/browser/ui/menu/menubar.css` places `.menubar-menu-items-holder` at 2000. `tileWorkbenchLayout.ts` gates menubar overlay handling on more than one layout tile, not the number of terminal panes. Even the overlay pointer rule alone does not remove opaque header pixels.

## Fix and verification

Commit `27e72f9aa2` places project chrome at 2499, below the titlebar menubar's enclosing stacking context (2500). The dropdown's own 2000 is relative to that context. No overlay lifecycle or native view changes.

- `scripts/test_multiplexer_menu.mjs` passed in headless Edge against the workbench, menubar and multiplexer styles. The CSS hunk reverse-applied cleanly to the development tree.
- Private-desktop Electron: the first row displayed fully, received the pointer and opened a terminal. Escape returned the same point to the header. Local capture: `_review/stall-ju2y1puv/menu.png`.
- Two-project Electron launch with sidebar hidden: the overlapping point (417, 42.5) hit the menu, then the active project header after Escape. `_review/stall-163971s2/menu.png` captures the active renderer, not the native sibling view.
- Handed off to the consolidated build session; installed release verification pending.
