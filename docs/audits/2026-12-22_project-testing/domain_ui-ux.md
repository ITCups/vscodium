# Domain Findings — UI, Visual Fidelity, & Accessibility

### F-004 — `◷` (`U+25F7`) rendered as missing-glyph tofu in Windows terminal fonts and lacked crisp `14px` tab icon geometry

- **Domain:** code-health
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** high
- **Status:** resolved
- **Evidence:** User screenshot (`uploaded_media_1797905809328.jpg`) showing `▯ Waiting` tofu boxes in both integrated terminals, confirmed by binary TTF `cmap` inspection of `C:/Windows/Fonts/{consola,CascadiaMono,CascadiaCode,segoeui,seguisym,lucon}.ttf`: `U+25F7` (`◷`) is absent from `consola.ttf`, `segoeui.ttf`, and `lucon.ttf`.
- **Impact:** Terminal statuslines in `agy` and `omp` displayed broken `▯` boxes during `Waiting`, and VSCodium's `14px` `.waiting_bg` terminal tab circle relied on font fallback for its icon.
- **Recommendation:** Replace `◷` (`U+25F7`) with universally supported single-cell `◌` (`U+25CC`, present in `consola.ttf`, `CascadiaMono.ttf`, `CascadiaCode.ttf`, `segoeui.ttf`, and `seguisym.ttf`) in `antigravity/statusline.py`, `oh-my-pi/extensions/statusline.ts`, and `terminalAttention.ts:detailGlyph('waiting_bg')`, use `$(watch)` codicon in standalone statusbar items, and draw pure-CSS `::before`/`::after` 12:15 clock hands (`#160c2e` on `#a78bfa`, >8.5:1 contrast) inside `.project-area-terminal-status-icon.waiting_bg` and `.terminal-tab-attention-icon.waiting_bg`. (Resolved and visually verified at 2x DPI across 4 themes and 200% zoom.)

### F-006 — Attention pills/badges lacked dark-on-light foregrounds in `vs-light`/`hc-light` and `@media (prefers-reduced-motion: reduce)` rules

- **Domain:** code-health
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** resolved
- **Evidence:** CSS audit and Matrix B Playwright Chrome contrast sweep across `projectArea.css`, `terminal.css`, and `multiplexer.css`: pastel dark-theme foregrounds (`#ffd48a`, `#e2bd82`, `#fecaca`, `#a7f3d0`, `#fde68a`, `#ddd6fe`, `#c4b5fd`, `#93c5fd`, `#b6bdc8`, `#a0a8b8`) over translucent fills dropped to ~1.3:1–1.8:1 contrast on `#ffffff`/`#f3f3f3` in `.monaco-workbench.vs` and `.monaco-workbench.hc-light`, and infinite keyframe animations (`projectAreaAttnPulseRing`, `projectAreaAttnPanePulse`, `projectAreaAttnSpin`, `terminalTabAttnSpin`, `multiplexerAttnBorderPulse`) continued running when `prefers-reduced-motion: reduce` was active.
- **Impact:** Tile header attention pills, Project Area `Terminal` utility badges, and `.ended` tab icons became illegible in light and High-Contrast Light themes, and motion-sensitive users could not suppress continuous animations via OS reduced-motion settings.
- **Recommendation:** Add `.monaco-workbench.vs` and `.monaco-workbench.hc-light` dark-on-light foreground/border rules (≥ 6.8:1 WCAG contrast) for all `.multiplexer-attn-pill`, `.project-area-utility-attn-badge`, and `.ended` status icons, add `@media (prefers-reduced-motion: reduce)` rules disabling infinite pulse/spin animations across `projectArea.css`, `terminal.css`, and `multiplexer.css`, and add `title` attributes on `.multiplexer-seg-machine-name` / `.multiplexer-seg-project-name` in `machineCapsule.ts`. (Resolved; `64 / 64` Matrix B 3-way browser cells pass `ui_invariant_probe.js` with `0` errors and `0` `low_contrast` warnings.)
