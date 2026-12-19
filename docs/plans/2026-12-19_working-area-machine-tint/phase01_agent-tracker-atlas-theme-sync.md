# Phase 01 — `agent-tracker`: Server-Side Atlas Theme Persistence & API

## Goal & Scope

Move Atlas's active palette (`Prism` / `Cobalt` / `Plum`) and per-machine color slot assignments (`0..5`) from browser-only `localStorage` into PostgreSQL in the `agent-tracker` repository (`phub path agent-tracker`), wire the Atlas SPA to hydrate and persist them (with a one-time migration seed from existing `localStorage`), and expose a read-only agent-key API (`GET /api/atlas/theme`) returning resolved hex colors.

## Files Touched (`agent-tracker`)

- `app/pg_migrations/0015_atlas_theme_settings.sql` *(new)*
- `app/atlas_theme.py` *(new)*
- `app/atlas_theme_routes.py` *(new)*
- `app/main.py` *(register `atlas_theme_routes.router`)*
- `frontend/src/atlas/runtime/controller.ts` *(hydrate/seed/persist palette & `machineColors`)*
- `frontend/src/lib/theme.ts` *(optional helper hook when palette switches outside Atlas)*
- `tests/test_atlas_theme.py` *(new)*
- `frontend/src/atlas/runtime/atlasThemeSync.test.ts` *(new, or extend existing atlas runtime tests)*

## Codebase Anchors

- **PostgreSQL migrations:** `app/db.py` (`MIGRATIONS_DIR = Path(__file__).resolve().parent / "pg_migrations"`, `migrate()`). Latest migration is `0014_native_host_idle_watchdog.sql`.
- **Per-owner Atlas settings precedent:** `app/atlas_summary.py` (`atlas_summary_settings` table keyed by `owner_id INTEGER PRIMARY KEY`) and `app/atlas_summary_routes.py` (`Owner = Annotated[Caller, Depends(owner)]`, `csrf(request, caller)`, `PRIVATE_HEADERS`).
- **Agent-key auth precedent:** `app/api.py` (`api_caller` dependency, `Caller.account_id`) and `app/atlas_routes.py` (`Agent = Annotated[Caller, Depends(api_caller)]`, `AtlasRead = Annotated[Caller, Depends(atlas_read_caller)]`).
- **Router registration:** `app/main.py` around lines 366–368 (`app.include_router(atlas_summary_routes.router)`).
- **Atlas frontend palette & machine colors:**
  - `frontend/src/atlas/runtime/canvas.ts` (`ZONE_COLORS` lines 56–62: `Prism`, `Cobalt`, `Plum`, 6 hex colors each).
  - `frontend/src/atlas/runtime/controller.ts` (palette load/save lines 877–893 & 1034–1045; `machineColors` Map and `machineColor()` lines 1113–1146).
  - `frontend/src/lib/theme.ts` (`STORAGE_KEY = "tracker:palette"`, `applyPalette()`).

## Ordered Implementation Steps

1. **Add migration `app/pg_migrations/0015_atlas_theme_settings.sql`:**
   - Create table `atlas_theme_settings`:
     - `owner_id BIGINT PRIMARY KEY`
     - `palette TEXT NOT NULL DEFAULT 'Prism'`
     - `machine_slots TEXT NOT NULL DEFAULT '{}'` *(JSON object mapping machine name -> integer `0..5`)*
     - `updated_at DOUBLE PRECISION NOT NULL`
2. **Implement `app/atlas_theme.py`:**
   - Define `ZONE_COLORS` matching `frontend/src/atlas/runtime/canvas.ts` verbatim (`Prism`, `Cobalt`, `Plum`).
   - Implement `validate_theme_payload(body)` enforcing:
     - `palette` in `("Prism", "Cobalt", "Plum")` (normalize `"Classic"` -> `"Prism"` or reject invalid strings with `ValueError`),
     - `machine_slots` is a dict of at most 128 entries, each key a non-empty string (`<= 200` chars, no NUL/whitespace-only) and value an integer `0 <= v < 6`.
   - Implement `get_theme(conn, owner_id)` returning `{ exists: bool, palette, palette_colors, machine_slots, machine_colors, updated_at }` where `machine_colors = { m: ZONE_COLORS[palette][slot] for m, slot in machine_slots.items() }`.
   - Implement `save_theme(conn, owner_id, palette, machine_slots, *, only_if_missing=False)`:
     - Upsert `(owner_id, palette, json_dumps(machine_slots), time.time())` (or `ON CONFLICT (owner_id) DO NOTHING` when `only_if_missing=True` to prevent two browsers racing during initial `localStorage` migration from overwriting each other).
3. **Implement `app/atlas_theme_routes.py` and register in `app/main.py`:**
   - `GET /atlas/theme` (`AtlasRead` caller) -> returns `get_theme(conn, caller.account_id)` with `PRIVATE_HEADERS`.
   - `PUT /atlas/theme` (`Owner` caller + `check_csrf`) -> validates body (supporting optional `seed_if_missing: bool = False`), calls `save_theme`, returns updated resolved payload (`422` on validation error).
   - `GET /api/atlas/theme` (`Agent` / `api_caller`) -> read-only endpoint returning `{ palette, palette_colors, machine_slots, machine_colors, updated_at }` scoped strictly to `caller.account_id` with `PRIVATE_HEADERS`.
4. **Wire Atlas SPA sync in `frontend/src/atlas/runtime/controller.ts`:**
   - On Atlas boot, fetch `GET /atlas/theme` asynchronously (never blocking initial canvas paint):
     - If `exists === true`: apply server `palette` (updating `prefs.palette`, `paletteSelect`, `document.body.dataset.palette`, and `localStorage` mirror) and merge/replace `machineColors` with server `machine_slots`, then trigger `draw()`.
     - If `exists === false`: seed the server once via `PUT /atlas/theme` (`{ palette: prefs.palette, machine_slots: Object.fromEntries(machineColors), seed_if_missing: true }`) using the CSRF header (`X-CSRF-Token`), preserving existing browser assignments.
   - Whenever the user changes `#palette` (`paletteSelect` change listener) OR `machineColor()` assigns a brand-new machine slot:
     - Schedule a debounced (~500ms) `PUT /atlas/theme` with current `palette` + `machine_slots` (suppressing re-entrant writes during hydration).
   - When Atlas is rendered in embedded/read-only mode (no CSRF / embed cookie without owner write rights), still hydrate from `GET /atlas/theme` and skip `PUT` cleanly without console errors.

## Caveats & Edge Cases

- **Classic site palette vs. Atlas palettes:** `frontend/src/lib/theme.ts` allows `"Classic"` on non-Atlas pages, while `controller.ts` maps `"classic"` -> `"Prism"` for Atlas. Preserve that normalization so switching site theme to Classic never writes an unsupported palette to `atlas_theme_settings`.
- **Two-browser first-seed race:** If two tabs open Atlas simultaneously before any server row exists, `seed_if_missing: true` (`INSERT ... ON CONFLICT DO NOTHING`) ensures the first tab wins and the second receives the committed server state instead of clobbering it.
- **Embedded Atlas (`ATLAS_EMBED_COOKIE`):** `GET /atlas/theme` should accept `AtlasRead` so embedded Atlas (including VSCodium's Integrated Browser via `projectHub.openAtlas`) receives the exact same theme, while `PUT /atlas/theme` requires `Owner` + CSRF.
- **Unassigned machines:** `GET /api/atlas/theme` must ONLY return machines actually present in `machine_slots` (never invent or fall back to `project_hub` `color_eff`), honoring the strict 1:1 Atlas contract.

## Potential Gaps & Pitfalls (with Recommendations)

- **Pitfall: `ZONE_COLORS` drift between Python and TypeScript.**
  - *Recommendation:* Add a pytest test in `tests/test_atlas_theme.py` that parses `ZONE_COLORS` from `frontend/src/atlas/runtime/canvas.ts` and asserts exact hex equality with `app.atlas_theme.ZONE_COLORS`.
- **Pitfall: `machineColor()` called during initial render before `GET /atlas/theme` resolves.**
  - *Recommendation:* Do not fire `PUT /atlas/theme` until initial `GET /atlas/theme` hydration has completed (or failed). If a new machine was assigned locally during that short window and isn't in the server's `machine_slots`, merge only the missing key into the server map (using an unused slot `0..5`) and then persist once.
- **Pitfall: Account isolation leak on `/api/atlas/theme`.**
  - *Recommendation:* Scope every query strictly by `caller.account_id` and test multi-account isolation explicitly in `tests/test_atlas_theme.py`.

## Planned Automated Regression Tests

- `tests/test_atlas_theme.py`:
  1. Default response when no row exists (`exists: false`, `palette: "Prism"`, empty `machine_slots`/`machine_colors`).
  2. `PUT /atlas/theme` requires `Owner` + valid CSRF; validates palette enum, slot range `0..5`, and max 128 machines (`422` on invalid input).
  3. `seed_if_missing: true` writes once and does not overwrite an existing server row.
  4. `GET /api/atlas/theme` works with agent key, resolves exact hex colors for `Prism`/`Cobalt`/`Plum`, and isolates accounts (`owner A` cannot see `owner B`).
  5. Exact parity check between `app.atlas_theme.ZONE_COLORS` and `frontend/src/atlas/runtime/canvas.ts`.
- Frontend unit test (`frontend/src/atlas/runtime/atlasThemeSync.test.ts`):
  - Hydrates server palette/slots, performs one-time `localStorage` seed when `exists: false`, debounces updates on palette change / new machine slot, and stays silent on network error.

## Verification Checks

- Run `uv run pytest tests/test_atlas_theme.py` in `agent-tracker`.
- Run frontend Vitest suite (`npm test` / `npx vitest run` in `agent-tracker/frontend`) and frontend build (`npm run build`) to confirm the SPA bundle compiles cleanly.
