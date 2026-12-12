# Docs Tracking & Ops Findings

### F-023 — Open investigation `docs/investigations/2026-12-01_modal-dialog-covered-and-unreadable-project-chrome--working-area/` lacks `[FIX-PENDING]_` prefix despite merged/installed fix
- **Domain:** docs-tracking
- **Severity:** medium
- **Confidence:** confirmed
- **Urgency:** normal
- **Status:** resolved (7dd1702: `git mv` renamed to `docs/investigations/[FIX-PENDING]_2026-12-01_modal-dialog-covered-and-unreadable-project-chrome--working-area/` and aligned `- **Status:** fix-pending`)
- **Location:** `docs/investigations/[FIX-PENDING]_2026-12-01_modal-dialog-covered-and-unreadable-project-chrome--working-area/README.md:4` and `fix.md:5-10,22`
- **Promoted-to:** *(none)*
- **Evidence:** Both `README.md:4` ("fix installed and isolated checks passed; owner acceptance in the corrected build is pending") and `fix.md:5-10` confirm the fix was merged (`a8e9575`) and installed side-by-side in the Working Area build, with only owner acceptance on the live workstation pending. However, the investigation directory remains unprefixed (`2026-12-01_...`) instead of `[FIX-PENDING]_2026-12-01_...` (or `[RESOLVED]_` if the owner has already verified it). Left unrenamed because this audit is report-only.
- **Impact:** Tracking audits and `agent-tracker` classify the investigation as still actively debugging rather than fix-pending/resolved.
- **Recommendation:** Confirm with the owner whether the corrected Working Area build has been accepted (if yes, `git mv` to `[RESOLVED]_`; otherwise `git mv` to `[FIX-PENDING]_` and align `- **Status:**`).

### F-025 — `docs/troubleshooting.md` TOC omits fork sections, `AGENTS.md` omits `vscode/` fork test commands, and plan README has minor spacing typos
- **Domain:** docs-ops
- **Severity:** low
- **Confidence:** confirmed
- **Urgency:** low
- **Status:** open *(partial: 7dd1702 added fork TOC entries and `<a id="project-multiplexer"></a>` to `docs/troubleshooting.md` and fixed spacing typos in `docs/plans/[COMPLETED]_2026-11-30_.../README.md`; `AGENTS.md` test-command addition left pending owner confirmation per `AGENTS.md` rules)*
- **Location:** `docs/troubleshooting.md:5-18,79,186`; `AGENTS.md:50-65`; `docs/plans/[COMPLETED]_2026-11-30_working-area-workflow-integration/README.md:11`
- **Promoted-to:** *(none)*
- **Evidence:**
  1. `docs/troubleshooting.md` adds `#### <a id="custom-build-remote-ssh"></a>Custom-build server downloads return HTTP 404` (`:79`) and `## Project Multiplexer` (`:186`, without an explicit `<a id=...>` anchor), but neither appears in the Table of Contents (`:5-18`).
  2. `AGENTS.md:50-65` documents only `python -m unittest discover -s scripts -v`, omitting how to run the 32 fork-touched `.test.ts` files inside `vscode/` (split across `npm run test-node` and `scripts\test.bat`) or `dev/custom-server-support/` verification.
  3. `docs/plans/[COMPLETED]_2026-11-30_working-area-workflow-integration/README.md:11` contains two missing-space typos (`on2026-12-01`, `commit38d3d53`).
- **Impact:** Operators and agents navigating troubleshooting docs or running fork tests can miss custom sections and `vscode/` test suites.
- **Recommendation:** Add the two fork sections to `docs/troubleshooting.md`'s TOC (with an explicit anchor on `## Project Multiplexer`), document the fork `vscode/` test commands in `AGENTS.md` (with owner approval per `AGENTS.md` rules), and fix the two typos in the plan README if touched.
