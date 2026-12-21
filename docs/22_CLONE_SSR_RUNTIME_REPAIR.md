# Clone SSR/runtime repair and evaluation

Updated: 2026-12-21. Changes remain uncommitted on `codex/clone-ssr-assets` pending the user's completion confirmation. Project and GitHub repository are now named **Cliene**. Historical session IDs, storage names and `CHROMASWARM_*` environment keys remain compatible.

## Implemented behavior

These paths apply to arbitrary Clone URLs; no Odama/Resend host checks, scene coordinates or selectors were added.

- Preserve inline CSS `url(...)` quoting/spacing when the URL does not change. React compares the SSR style text during hydration; normalizing quotes caused Resend error #418. SVG asset fragments are preserved.
- Serve captured original asset paths with their exact content query through the source manifest whitelist. CDN path collisions and unknown API/routes are not proxied.
- Record public feature-flag evaluation as an unavailable frontend dependency, without implementing the source service or exporting its payload. Ordinary POST writes and page/asset failures remain blocking. Native acceptance explicitly leaves feature-flag variants unverified.
- Identify exported sections by a unique source element selector as well as their positional path. React hydration/animation portals can insert siblings; an equal-size decorative layer must not steal the hero marker. Existing source DOM/layout remains unchanged.
- B10 records missing static GET/404 requests. An anonymous, bounded recovery fetches the requested files from the recorded source origin into the source manifest. API/auth paths, HTML/JSON responses, foreign preview origins and redirects are excluded. The graph must rebuild through B8–B10 and recheck all errors; recovery is limited to the shared two-round asset-discovery budget. The generated app is not manually patched.
- Runtime asset discovery excludes ephemeral `blob:`/`data:` URLs. Browser-generated texture/worker URLs otherwise changed on each load and incorrectly triggered repeated rebuilds. Real public HTTP(S) assets remain eligible.
- Master QA installs its read-only probe and reads it in one evaluation, waits for a readable document body, retries document-replacement errors at most three times, and propagates ordinary JavaScript errors. Navigation counts as a real button response. Source snapshots restore their recorded experience before continuing after navigation and at breakpoint checks, rather than waiting indefinitely for global network idle.
- Master reference inspection uses actual hit-testable client rectangles for wrapped inline links; assistive-only controls use verified keyboard focus and are reported separately. Unreachable canvas-projected controls remain partial.
- Saved failed build checkpoints can resume through B8 using the approved plan; successful completion and QA are still required. Native comparison writes video paths correctly for relative workspace roots and prioritizes actual renderer/motion targets over decorative SVGs.

## Validation

Latest combined backend regression: **67 passed, 1 skipped** (`test_qa`, `test_source_snapshot`, `test_build`, `test_clone_dependencies`, `test_experience_audit`). This includes real Chromium document replacement, navigation restoration, inert-button/JS-error detection, source-only asset recovery, rebuild/budget gates, blob exclusion and existing shared QA fixtures. These results overlap earlier suites and must not be added as distinct test counts.

Resend smoke evidence: `workspaces/s-cliene-resend-ssr-20261215/evaluation/night-20261221/`.

- Uses the previously captured SSR bundle and current production B8–B10 methods, **not** a complete B1–B12 benchmark.
- Playwright fixes browser `Date` to local 23:00 to reproduce the time-dependent video variant; timers and RAF run normally. No application code is patched.
- First B10: two real 404s (`3d-integrate-night-fallback.jpg`, `3d-integrate-night.mp4`).
- Recovery retained both files; the source bundle was imported again through production build methods.
- Second B10: no missing sections and no console/asset/JavaScript errors. Feature-flag/source API dependencies remain documented warnings, not implementations or certified variants.

## Odama evidence and remaining scope

The fresh original run `s-cliene-odama-identity-20261215` passed B10, then ran three native capture rounds. Each completed pair recorded 37 scroll frames and 18 controls per side. Its final native failures were six internal navigation outcomes; six FAQ interactions could not be activated on the original and remain unverified. Neither side reported page JavaScript errors in the final native capture. This is runtime/interaction evidence, not pixel-perfect animation certification.

The original run stopped at B11 because a mode button navigated while Master QA was evaluating its probe. Its first outcome and evidence are preserved. A consistent SQLite backup in `evaluation/resume-20261221/` is being resumed through the real `PipelineRunner.continue_run`, B8–B10, native audit and Master QA using the fixes above. Source hashes and independent progress/result files are retained there. The resumed run exposed a second transition race (the new document had no body yet); its outcome is preserved. The subsequent real Master interaction smoke finished all 46 controls without a probe exception and retained eight actual findings. A new complete run from B1, `s-cliene-odama-full-20261221`, now uses all fixes and freshly reads the current source. Its final outcome is pending.

Known limits remain explicit: linked-page assets do not currently constitute a complete exported linked-page route; original FAQ/canvas-projected controls may not be hit-testable through DOM coordinates; unavailable vision/feature services cannot certify semantics/variants. Native finite samples do not prove every animation frame. Reusing captured source JS/WebGL is not an independently generated Three.js reconstruction.

## Shared-code note

`build/runtime.py`, `state_machine/graph.py` and `qa/master.py` have shared entry points. Source recovery/rebuild and experience restoration are gated by Clone/source-snapshot state. The atomic read/retry and real navigation response detection are general QA correctness fixes; Creative's existing seeded defect tests and shared build tests pass. Creative design decisions and templates are unchanged by these repairs.


## Local environment after folder rename

The moved virtualenv still had absolute `ChromaSwarm/backend/.venv` paths in its console scripts and activation files. Thirty generated local files were relocated to the actual `Cliene/backend/.venv` path (backup: `/tmp/cliene-venv-relocation-20261221`); installed packages and the running benchmark were not replaced. `uv run uvicorn --version`, `uv run pytest --version` and `uv run playwright --version` now use the project's environment successfully. These ignored virtualenv files are local setup, not source changes to commit.
