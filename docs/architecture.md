# Repository architecture

The installable Python package uses the standard `src/` layout, so imports work
through an installed package rather than accidentally through the working directory.

| Location | Responsibility |
| --- | --- |
| `src/shruti/models.py` | Typed sentence, assertion, review and experiment settings |
| `src/shruti/normalize.py` | Conservative, deterministic transcript screening |
| `src/shruti/provider.py` | Explicit Sarvam REST transport, response validation and errors |
| `src/shruti/store.py` | Evidence ledger, permissions, reservations, human review |
| `src/shruti/experiment.py` | Controlled runs, matched reports and confirmation rules |
| `src/shruti/controls.py` | Consenting human controls and evaluator error counts |
| `src/shruti/pilot.py`, `starter.py` | Import local drafts and seed public examples without approval |
| `src/shruti/workspace/views.py` | Product frontend: projects, test-case editor, comparison history |
| `src/shruti/workspace/service.py` | Draft validation, deterministic variants and typed comparison |
| `src/shruti/workspace/database.py` | Versioned SQLite database, immutable draft and check records |
| `src/shruti/workspace/server.py` | Loopback-only HTTP routing, origin and CSRF checks |
| `src/shruti/cli.py`, `web.py` | CLI and local-only research console |
| `src/shruti/console_view.py`, `dashboard.py` | Presentation, read-only corpus inventory and credential-free aggregates |
| `src/shruti/lab.py` | Pair eligibility, exact review, conservative budgets and confirmation plans |
| `tests/` | Offline unit and integration regression tests |
| `examples/` | Public synthetic examples, not live evidence |
| `docs/` | Protocol and engineering documentation |
| `scripts/` | Maintenance and publication safety checks |
| `private/` (ignored) | Local runtime settings, reviewed scripts and evidence |

The console and CLI use the same experiment, provider and store modules. Neither
the transcript normalizer nor a candidate text model can confirm a speech
failure. That judgment is reserved for recorded independent listening.

No API key or provider identifier should be committed. The generated virtual
environment, build metadata and caches are hidden in VS Code's Explorer but not
deleted. Private evidence remains available locally; it is omitted from search
and Git.

## Offline product data flow

Browser → same-origin forms → Studio server → typed service → SQLite.
The service calls the local normalizer, with no provider credentials or provider requests.
Projects own draft cases, each case owns immutable saved comparisons; foreign keys
prevent orphan rows. The database is separate from the evidence ledger. Restarting
Studio keeps the draft library and check history. Exported records are explicitly
marked as offline, not verified speech evidence.

The existing research engine is a separate later-stage integration.
The default launcher starts Studio; `--research` starts the separately gated
research console instead. Neither loopback server is intended for public hosting.

## Connected React Studio

`web/src/App.jsx` is the product UI. The Vite-built static assets are served by
Python on the same loopback origin as `/api/studio`, `/api/check`,
`/api/runs`, `/results.json`, `/report.md` and authorized local audio reads.
There is no cross-port proxy or relaxed CSRF check. The backend selects typed
assertions from the current pilot revision and stores each manually supplied
text check in the v2 workspace database. It never treats those checks as
provider runs or human judgments. `/library` retains the editable project
workspace. The separate read-only evidence view is labelled, not blind. Actual
provider experiments and independent listening continue in the research console.

## Four-pillar platform

- `acoustic_model.py`: original learned acoustic triage over bounded WAV windows, immutable packaged JSON weights and model/audio digests. CPU inference, synthetic calibration only; separate from human annotations.
- `acoustics.py`: bounded integer PCM WAV parser, waveform/energy/pitch/spectrogram, heuristic pause and breath regions, explicit settings and limitations.
- `workspace/hub.py`: separate private SQLite database for datasets, validated raw audio BLOBs, source attestations, digests, profiles, annotations, comparison records and referential safeguards.
- `comparison.py`: descriptive measured values, raw signed differences, event summaries, deterministic JSON and CSV.
- `stress.py`: descriptive repeated-recording distributions by source, candidate vs manual observation separation.
- `workspace/platform_api.py`: same-origin CSRF-protected JSON endpoints and bounded uploads; controlled import of real saved research ledger audio only.
- `web/src/components/Platform.jsx`: dashboard, Hub, Anatomy, Comparison and acoustic stress analysis. No public backend or remote audio upload.

Studio is loopback-only on 8766, optional process-scoped passphrase lock. The separately started research console on 8767 retains verified credit caps, exact review, blind listening, and real provider evidence. No key is saved in project/Hub data or shipped to React.

## User journey and frontend organization

- WorkspaceShell groups project, voice-engineering and reliability research tools; URL hash routes are view-only navigation, and desktop/mobile navigation is responsive.
- OverviewDashboard renders real local counts and a goal-directed first-run path. Explicit example creation via `/api/hub/demo` generates original non-speech calibration fixtures, saves them with separate labels and reuses exact digests on repeat.
- ProjectsPanel uses same-origin JSON project/case/check endpoints to operate the existing private WorkspaceDB, while preserving the old HTML entry points.
- Public `docs/` includes a role-selectable walkthrough, fixed scripted demo and local launch instructions. The public page cannot access any private data and does not claim real model measurements.

## Dimensional mascot and interaction motion

The original layered myna SVG in `docs/assets/myna.svg` is the visual source for the workspace brand, header mascot and home hero. The React component scopes SVG gradient IDs per instance and animates its independent body, head, eye, wing and tail joints with GSAP. The branch and feet stay anchored. Idle loops pause when offscreen or the tab is hidden, are cleaned up at unmount, and stop on reduced-motion preference changes. Button feedback is delegated at the shell and never delays an action or replaces native keyboard focus.

The public hero uses an independently animated copy of the same authored vector artwork, with a static `picture` source for reduced motion. No additional tracking, remote assets or provider requests are involved.

## Model training and serving

`scripts/train_signal_model.py` generates three independent seeded non-speech calibration splits and fits a softmax classifier; validation selects an abstention threshold before final evaluation. `/api/hub/model` exposes packaged metadata, and the same-origin CSRF-protected `POST /api/hub/model-inspect` reads only a selected local sample. The analysis semaphore bounds concurrent computation. No private sample is used for training, no external requests execute, and model predictions never write annotations or research evidence. See the [model card](signal-model.md).
