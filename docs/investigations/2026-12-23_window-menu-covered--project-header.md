# Project header covers the window menu

Reported 2026-12-23: the machine/project capsule and header paint across the first row of the Terminal dropdown. Check both rendered pixels and pointer targeting in a single-project Working Area.

## Reproduction

Installed Windows Multiplexer 1.143.17976, clean profile, extensions disabled, classic menu, command center off, default zoom, 1200 × 800. Open one local project with `--project-multiplexer` and click the window's **Terminal** menu with the project header beneath the dropdown. Reproduced in three isolated launches, including one running OMP 19.7.5.

The header obscured **New Terminal** but left **Split Terminal** readable. The first item's rectangle was x=296–621, y=30.5–54.5. At y=42.5, hit tests at x≈351, 458 and 599 returned the header, project name or header controls ahead of the menu. Local screenshot: `_review/stall-cvu1e3av/menu.png`.

## Cause and fix criteria

`patches/90-project-multiplexer.patch` places `.native-multiplexer` at z-index 2530; `vs/base/browser/ui/menu/menubar.css` places `.menubar-menu-items-holder` at 2000. `tileWorkbenchLayout.ts` gates menubar overlay handling on more than one layout tile, not the number of terminal panes. Even the overlay pointer rule alone does not remove opaque header pixels.

Ensure the menu paints above the header and receives clicks in both single- and multi-tile layouts. Verify dismissal restores project controls. No product change.
