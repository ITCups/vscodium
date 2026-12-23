# 02 — Live subtabs, docking and lazy Atlas

**Depends on 01.** Make the project-independent group usable as one tile, two detached tiles or a regrouped pair. Keep the model generic but implement only the two approved page types.

## Anchors

Under `vscode/src/vs/`: `workbench/electron-browser/multiplexer/{workingAreaSurfaces.ts,workingAreaDocking.ts,multiplexerClient.ts,multiplexer.contribution.ts,multiplexer.css}` (`WorkingAreaSurfaces`, `mountWorkingAreaSurfaceHeader`, `resolveSurfaceReopenCommand`, `sanitizePersistedBrowserUrl`); `workbench/contrib/browserView/electron-browser/features/browserTabManagementFeatures.ts` (`isAtlasBootstrapUrl`); `platform/multiplexer/electron-main/{multiplexerMainService.ts,multiplexerWindow.ts,hostedSurface.ts}`. Persist changes in `patches/90-project-multiplexer.patch`.

## Ordered work

1. Mount an accessible tab strip in the group header with a separate whole-tile drag handle. Provide tab names, selected state, roving focus, arrow navigation, keyboard activation, close and keyboard equivalents for moving out or regrouping. Keep the header usable at narrow widths and high zoom. Keyboard focus traversal alone must not trigger browser creation.
2. Resolve `projectHub.showStartPage` through the existing extension command path into the intended host part. Coordinate with extension startup so only one page opens. Resolve Atlas through `projectHub.openAtlas` and its browser handoff; check command availability and actual routing in the installed extension before relying on it. Use a scoped request identity for the intended host/tab, not a global title search. Do not embed an endpoint or save a bootstrap ticket.
3. Track unloaded, loading, ready and failed state per live tab. A dormant Atlas has no browser, navigation or bootstrap request. Explicit selection, Open Atlas or restoring a selected Atlas starts one shared activation. Reuse an existing page on subsequent selections. When the result arrives, verify host, tab and activation generation; moving a tab must follow its ID, closing it must discard obsolete results, switching away must not pull focus back. Keep the other page usable while loading; show a local retry action on failure.
4. Route existing Open Atlas and Start Page commands to a matching grouped or detached tab in the same Working Area. For an explicitly reopened closed tab, prefer the surviving starter group, otherwise create a new leaf. Preserve ordinary standalone behavior and existing unrelated project-owned browser surfaces. Avoid recursive command dispatch when materializing a page.
5. Implement same-strip reorder, edge/rim detach and drop onto another compatible strip to regroup. Use phase 01 atomic operations; center swaps for ordinary tiles stay unchanged. Preserve live webview/browser state and native input bounds while moving or hiding content. Reject incompatible or cross-window drops without disposing the source. Save the resulting group selection and placement after successful moves only.

## Pitfalls and checks

- The existing Atlas bootstrap path can promote a separate browser tile. Intercept only the correlated request before that promotion. A hidden native view can still cover neighbors: explicitly hide it, remove it from focus navigation and recompute bounds on reveal.
- Extend `workbench/electron-browser/multiplexer/test/{workingAreaSurfaces.test.ts,workingAreaDocking.test.ts}`. Count command, browser and navigation calls before selection, on rapid repeated activation, after retry and after detach. Exercise delayed completion after close, focus change and host disposal. Assert no credential-bearing URL in serialized state or diagnostics.
- In an isolated desktop profile, inspect the actual shared header, keyboard focus, both split directions, resize, rejoin and reload. Verify both detach directions preserve page state and one group's close cannot remove another host's page. Check existing promoted terminal and file drops remain unchanged.
