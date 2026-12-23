# Intermittent OMP display stalls in Working Area

Reported 2026-12-23: nested OMP terminals stop updating and sometimes recover. The supplied screenshot shows four panes. Check producer progress separately from rendered output; a stationary prompt alone is not a stall.

## Surface coverage and evidence

Installed Windows Multiplexer 1.143.17976, unswitched private desktops, clean profiles, extensions disabled. Opened one local project and split Terminal right, then both sides down. No owner window or session was driven.

- OMP 19.7.5: all four prompts displayed distinct typed strings. No prompts submitted or live model/tool traffic exercised. Local capture: `_review/stall-cvu1e3av/typed.png`.
- Synthetic control: four Node processes wrote synchronized updates (DEC 2026) every 50 ms, encoding their sequence in a colored rectangle and logging a counter after stdout writes. Sampled rendered pixels 34 times over 11 seconds, opening and dismissing Terminal twice. Repeated with GPU acceleration on, images and ConPTY DLL enabled as in the user settings, adding a Kitty image every 30 writes. All four image layers appeared.
- Each pane changed on every consecutive sample in both runs. Of 272 pane observations, 268 had readable nonzero producer counters; four reads returned zero. Rendered counters were within two ticks of the preceding valid producer samples. Local evidence: `_review/stall-_ra5vm4c/` and `_review/stall-q2auyzuh/` (`samples.json`, `frame0.png` through `frame33.png`). This does not exclude short stalls between samples or failures under sustained real workloads.

## Leads, not established causes

The existing application logs under `VSCodium - Insiders/logs/20261223T082406/` show a six-second PTY host heartbeat warning at 10:29:23 (`main.log`) and a child-document canvas creation exception at 11:59:26 (`window1000000001/renderer.log`, xterm `ImageStorage.render` → `insertLayerToDom` → `createCanvas`). Neither has a matched user stall timestamp.

Next: correlate a timed incident with simultaneous output in another pane and compare producer, PTY delivery and paint timestamps. Check whether a terminal was moved to a separate surface or displayed an image. No product change.
