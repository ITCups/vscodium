# Theme scope and project handles

Parent: [Investigation](README.md).

The screenshot shows near-black header controls on dark gray and white Project buttons clipped in global/compact chrome. `MultiplexerContribution.render` appends its root to document.body; header CSS relies on workbench-scoped --vscode-* variables. `ProjectCombinationContribution` independently adds an unstyled fixed body button for every project window, including already-draggable working-area runtimes.

Retain current product layout and interactions, using existing workbench theme/container conventions rather than hardcoded colors. Working-area headers already provide the tile drag source; do not duplicate it with a floating Project button. Preserve a discoverable, properly themed ordinary-window drag handle and existing keyboard/command alternatives. Verify dark/light/high-contrast variable resolution and narrow-header geometry where the repaired surface is exercised; do not hide ownership labels or remove actions to make a screenshot look clean.

Repair: attach tile chrome inside its themed workbench container; inherit foreground/font, retain a 96px minimum project label and horizontally scroll controls independently from resize sashes. Layer chrome below native workbench overlays and hide it during modal reservation. Ordinary-window drag handles are themed status-bar buttons; tile runtimes do not duplicate them. Hidden status bars retain the Combine Project Window command alternative.

Rendered/resolved evidence: final isolated two-project run `e5b88d7d` resolves dark foreground/background to rgb(191,191,191)/rgb(25,26,27), light to rgb(51,51,51)/rgb(243,243,243), high-contrast dark foreground to white. A 276px compact tile retains a 96px label, themed workbench ancestry and no duplicate handle. Actual trust-dialog and compact-tile captures were inspected; theme-service values are not a claim that every theme's compositor frame was captured.
