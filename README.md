# Shruti (श्रुति)

*A little bird that listens carefully.*

**Listen deeper. Build better.**

Shruti is a private, local-first Voice AI engineering and research platform. It brings speech dataset infrastructure, acoustic measurements, controlled Indian-language speech reliability checks, and human/synthetic comparisons into one workbench. It measures observable features; it does not infer identity, certify speech quality, clone voices, or claim that synthetic breathing differs from human breathing without genuine evidence.

**Current implementation:** four working pillars in React/Python/SQLite, plus the separately gated Sarvam research console. The local workflow does not require credentials or paid services. No actual provider performance or verified human listening results are claimed by the repository. Organizer-private settings and preview materials are excluded.

## First-time user journey

1. Open the [public website](https://vedrajsingh21.github.io/shruti/) and choose the workflow for voice engineering, speech research or application development.
2. Run the local full-stack Studio. Overview shows actual workspace counts, the three-step guide and recent recordings.
3. Start with a recording in Shruti Hub or select **Explore an example** to create two labelled non-speech calibration signals locally. They are artificial engineering fixtures, not human speech or provider output; repeating the action reuses the same demo dataset.
4. Inspect waveform, pitch, spectrum and candidate regions in Voice Anatomy. Add real consenting recordings, annotations and acoustic profiles when appropriate.
5. Compare two saved recordings or a measured reference in Comparison Lab, or analyze repeated recordings in Voice Stress Lab, then export reproducible reports.
6. Projects lets you create private draft test libraries, define critical fields and compare supplied scripts/transcripts directly in the React workspace. Reliability Benchmark retains the synthetic pilot.
7. For actual speech research, open the separately gated console on port 8767 only when ready to verify free API credits and human review.

The responsive workspace navigation groups tools by purpose. Shareable hash routes select a view, not private audio or credentials; the public site has a role-selectable tour, real measurements of non-speech calibration fixtures, a written reliability example and no private backend.

## Four core pillars

| Pillar | Implemented local workflow |
| --- | --- |
| Voice Anatomy | Run our original CPU-trained Signal model for acoustic triage; upload bounded integer PCM WAV, inspect waveform, compact spectrogram, RMS/energy, pitch estimates, clipping, detected pauses and unverified breath candidates. Manually annotate an interval only after listening; export JSON/CSV. |
| Shruti Hub | Private datasets, technical integrity validation, WAV and optional transcript storage, source/rights attestations, SHA-256 provenance, reusable acoustic reference profiles and controlled deletion. Profiles contain measured properties, not voice clones. |
| Voice Stress Lab | Existing typed Hindi critical-field checker, synthetic pilot, controlled provider experiments and repeat confirmation through the research console. Offline acoustic repeated-series analysis and private reports preserve uncertainty and separate candidate from verified observations. |
| Comparison Lab | Compare two recordings or a saved acoustic profile and a recording, inspect raw values and signed differences, save experiments, export JSON/CSV, play actual stored audio. No artificial naturalness score. |

A single-recording heuristic is not a validated breath detector. Pitch and activity estimates can fail for noise, silence, clipped or multi-speaker audio. Compare matched text, voices, conditions, and settings; use repeated trials and independent listening. The project includes a public informational site and a locally executable product, **not** a public multi-user audio-upload service.

## Our own model: Shruti Signal v1

Shruti includes an original lightweight acoustic classifier fitted from scratch
on CPU, without a paid API or borrowed recordings. In Voice Anatomy, run the
model on a saved recording to locate quiet, periodic and noise-like 80 ms
signal windows; listen to the result and export it with model/audio digests.
It abstains on low scores or out-of-range features. The held-out calibration
set achieved 478/480 correct windows (2 abstentions), using **artificial
non-speech signals only**; real speech or breath-detection accuracy is unknown.
See the [model card](docs/signal-model.md) for the reproducible training
procedure, full results and limitations.

```bash
shruti model-info
shruti model-inspect recording.wav
```

## What the product foundation does

- Create named projects and save fictional test cases with baseline and variant scripts, exact expected values and role anchors.
- Generate draft ASCII/Devanagari digit representations without an LLM, or write custom variants.
- Run script checks and compare manually supplied transcripts, with matches, potential mismatches and unresolved outcomes visible side by side.
- Save checks persistently in SQLite and export a private JSON project report. Offline comparisons are never counted as live speech evidence.
- Start the entire product without API credentials, billing, private model configuration or an external database.

## Privacy and local operation

- Default Studio binds to loopback only. This is a single-user workspace, not a public service. On a shared machine run `run_shruti.bat --lock` (or `sh run_shruti.sh --lock`); set a local passphrase in the hidden terminal prompt and use username `shruti` in your browser. Passphrase protection is process-scoped and does not encrypt data at rest. Do not reuse an online account password.
- Raw WAVs and derivatives live in ignored `private/hub.sqlite3` with bounded total storage; separate project and research evidence databases remain intact. No raw audio or keys are sent to the browser beyond explicitly requested local playback. No provider call is made by Voice Anatomy, Hub or Comparison Lab.
- WAV validation accepts standard integer PCM, 8–48 kHz, mono/stereo, up to 60 seconds and 16 MiB. The browser recorder requires explicit microphone permission, stops automatically and saves a WAV only after you confirm rights and click upload. No uploaded or human audio is used for training; Signal v1 uses generated calibration signals only.
- Delete a comparison/profile before deleting its referenced recordings. Deletion removes active records; it is not a forensic secure-erase guarantee. Public community publishing will require moderation, licenses and real multi-user authentication.

## Existing research engine

- Same-content baseline/variant pairs with strict human approval bound to each exact sentence hash.
- REST text-to-speech with an explicitly configured model and voice; fixed language, pace, pitch, loudness and WAV output. No fallback model, automatic retries or assumed free quota.
- Saaras v4 in `verbatim` mode with no target-value prompting.
- Optional configured Sarvam chat-model candidate text proposals (`shruti suggest`), separately budgeted and always unapproved until independent human review. No LLM-based truth verdict.
- Typed screening of INR amounts and paise, dates (DD/MM/YYYY), explicit times, text identifiers with leading zeros, measurements, and independent acronym assertions. Unknown or ambiguous extraction stays unresolved.
- Immutable unique run identifiers, SQLite evidence and a private per-run audio file plus digest, request IDs, warning metadata and call timing. All calls reserve bounded lifetime budget before execution, including failures. Human reviewers record what they heard before seeing the expected value or automated verdict.
- Matched outcome report with human-resolved A/B/C/D counts and separate unresolved count. Five fresh baseline and five fresh variant runs support a strictly descriptive confirmation rule. This is not a statistical significance test.

## Setup (Python 3.11+; Node.js 22+ recommended for React)

### Fresh clone on Windows

Open PowerShell in the folder where you keep projects:

```powershell
git clone https://github.com/VedrajSingh21/shruti.git
cd shruti
.\run_shruti.bat
```

For an existing clone, stop the running server, run `git pull --ff-only`, then launch the same batch file. On macOS/Linux use `sh run_shruti.sh`.

Open **http://127.0.0.1:8766/**. The launcher builds the React frontend when Node.js/npm is installed, then serves it together with the Python API on one loopback origin. The dashboard links all four pillars. Start in Shruti Hub: create a dataset, upload a consenting PCM WAV (or explicitly record from the microphone), inspect it in Voice Anatomy, save a measured acoustic profile, and compare two references in Comparison Lab. The original Voice Stress Lab reliability tests remain available. Select an eligible draft case, use a baseline/variation or paste fictional text, confirm the fictional-data checkbox, and run the typed offline check. The result and history persist in `private/workspace.sqlite3`. The Runs & Audio tab reads the separate local evidence ledger and plays actual saved clips only, while the report downloads the real aggregate. Choose **Projects** for the integrated editable test library. No model or key prompt appears. Use `run_shruti.bat --html` or `sh run_shruti.sh --html` to use the Python project library without Node.js.

For frontend development, `npm --prefix web ci` then `npm --prefix web run dev` opens a design-only Vite preview. It intentionally cannot mutate local evidence. To exercise the real checker, run `npm --prefix web run build` then `shruti workspace --frontend web/dist`. Do not relax Host/Origin/CSRF checks or expose the local server to the internet.

When you are ready for the separate research stage, open a second terminal in the repository and run `run_shruti.bat --research` (Windows) or `sh run_shruti.sh --research` (macOS/Linux). This explicit path opens the research console on **http://127.0.0.1:8767/** while Studio remains on 8766. It prompts for private model configuration only when needed and enables the gated console. No API call occurs merely on startup. After an authorized real run, refresh Runs & Audio in Studio and import its stored WAV into a private dataset only when organizer rules permit.

For manual installation:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
shruti --help
```

Start with a text-only demonstration that makes no network request:

```bash
shruti screen-text examples/installment-baseline.json 'आपकी किस्त सौ रुपये है।'
```

This is a manually supplied transcript, **not** generated speech or experimental evidence.

### Product workspace

Run `shruti workspace` directly for the Python project library, or `shruti workspace --frontend web/dist` after a React build. This starts the local frontend, HTTP backend and versioned SQLite database in one process. No third-party credentials are needed. Create a fictional case with a single critical-field assertion and its baseline/variant scripts, then run a written-script check or compare supplied transcripts. Saved input and output are private; export JSON only when you intend to share it. The product deliberately separates this data from actual research evidence.

### Private research console (later integration stage)

Use `shruti setup-local` to initialize the public synthetic starter, then `shruti console` to open the loopback-only workspace at http://127.0.0.1:8766. It includes an overview, local corpus inventory, protocol, aggregate evidence dashboard and separate blind listening workspace. The results view can download aggregate JSON without raw audio, model/voice identifiers, transcripts or API keys; inspect it before sharing. Independent pilot review and human judgment remain required. It has no external fonts or browser network requests by default. To enable the explicitly approved first live pair use `shruti console --port 8767 --allow-live --private-config private/runtime.env`; the private configuration contains organizer-assigned identifiers, not secrets. Enter your API key in the masked field directly, never paste your entire environment file. The key stays in process memory for up to 30 minutes and is cleared after the attempt. The first pair runs only after independent review and explicit free-credit confirmation. Do not expose the console to the internet, reverse proxy or tunnel. The console is a local tool, not a security boundary between different people sharing the same computer.

### Experiment lab

The local **Lab** tab lets you choose any eligible baseline/variant in your private corpus, record genuine independent review of its exact displayed text, authorize a screening pair or one fresh confirmation repeat, and inspect confirmation progress. All provider calls are made on the local Python backend, never by browser code. Configure conservative lifetime caps in the ignored `private/runtime.env` and restart when idle; the initial 2+2 cap is purposefully small. A click cannot trigger a batch, a fallback, or an automatic retry. Review clips in the blind listener tab before using results.

### Private live experiment setup

Receive actual beta access and model/voice configuration directly from Sarvam. Set `SARVAM_TTS_MODEL`, `SARVAM_TTS_VOICE` and (for candidate generation only) `SARVAM_CANDIDATE_MODEL` in a private environment, never commit or post them. Set `SARVAM_API_KEY` privately, or let the interactive CLI request it without echo and use it only in process memory. The `.env.example` lists variables, not values; it is not automatically loaded. Verify remaining free hackathon credits and that billing cannot incur a charge; set lifetime `SHRUTI_MAX_TTS_CALLS` and `SHRUTI_MAX_ASR_CALLS` for a conservative cap (the first pair needs 2 of each). Caps count reservations across the same SQLite store, including failed calls. Do not use a second store to defeat this budget. No purchase or top-up is needed or requested.

1. Generate one baseline and one variant JSON **with identical typed assertions** and independently verify the Hindi phrases, expected values and role labels. Keep actual pilot data private. `shruti import-pilot <private-draft.json>` imports an unapproved draft and excludes held identifiers. Never use real OTPs, account identifiers, personal data or medical instructions.
2. An independent fluent human reviewer, not this software, runs `shruti review-sentence examples/installment-baseline.json reviewer-alias private/baseline.json` (and likewise for the variant). If corrections are necessary, update and re-review. The review record is a self-attestation, not a cryptographic identity proof; project maintainers must verify it is genuine.
3. Once the free credit balance is verified, run `shruti run-pair private/baseline.json private/variant.json --free-credit-confirmed`. A pair returns IDs only and preserves raw evidence privately. Play the two `private/evidence/audio/<run_id>.wav` files in a standard audio player without looking at the expected values/ASR result. A separate listener should write exactly what they heard. The project does not automatically generate or fake human control recordings.
4. `shruti listen RUN_ID REVIEWER 'heard verbatim text'` records the blind listening statement, `shruti reveal RUN_ID REVIEWER` reveals private evidence locally, and `shruti verdict RUN_ID REVIEWER human_verified_pass` (or `human_confirmed_speech_failure`, `unresolved_evaluation`, `ambiguous_input`) records their judgment. If listeners disagree, the run is unresolved. Never treat automated mismatch as a confirmed speech failure.
5. `shruti report` summarizes only complete human-resolved pairs. For a confirmation, repeat `run-pair` with `--phase confirmation --pair-id SAME_ID` five times, interleaving baseline and variant, using unchanged text/settings, each with new synthesis. Reserve ten fresh TTS and ASR calls before confirmation; `shruti report --confirm-pair SAME_ID` gives the exact failure counts. Run IDs are never reused.

For actual consenting human control recordings use `shruti control-recording` with an independently reviewed synthetic input, existing WAV file, verified correct/incorrect ground truth, consent and free-credit flags. `shruti controls-report` reports correct/incorrect resolved denominators, false alarms, missed errors, duplicates and unresolved controls. No synthetic recording is represented as a human control.

See [research protocol](docs/protocol.md) for sampling, controls, limitations and publication boundaries.

## Public project website

The static, responsive project page is in `docs/index.html`. It contains a role-specific walkthrough, a fixed fictional written example and measured non-speech calibration signals only: no real API requests, private settings, raw speech evidence or credentials. Preview locally with `python -m http.server 8080 --bind 127.0.0.1 --directory docs`, then visit `http://127.0.0.1:8080/`. To publish using GitHub Pages, choose **Deploy from a branch**, `main`, `/docs` in repository Settings → Pages. Do not publish `private/`, expose the live local console, or put an API key in static files. The local research console is the only browser interface for actual experiments; Studio is the offline product workspace. Do not expose either local server publicly.

## Build order

1. Product frontend: Studio projects, cases and comparison views.
2. Backend: typed draft validation and deterministic checking.
3. Data and server: local versioned SQLite and loopback HTTP, no external database or fees.
4. Provider integration: connect the existing separately gated Sarvam research engine to Studio after the offline foundation is validated; independent review, free-credit authorization and real listening remain required.
5. Deployment: public informational website on GitHub Pages and locally executable Studio. Public live backend deployment requires separate access control, quota governance and organizer permission; do not publish the private API or credentials.

## Offline CLI examples

```bash
shruti inspect recording.wav
shruti compare-audio reference.wav candidate.wav
shruti hub-validate DATASET_ID
```

Only inspect audio you have the right to use. CLI outputs are descriptive local measurements, not evidence of a model defect.

## Repository layout

```text
shruti/
├── src/shruti/    # Installable application and research engine
├── tests/         # Offline regression tests
├── docs/          # Protocol and architecture
├── examples/      # Public synthetic example inputs
├── scripts/       # Repository safety tooling
├── private/       # Local only; ignored by Git
├── pyproject.toml
├── run_shruti.bat
└── run_shruti.sh
```

See the [architecture guide](docs/architecture.md) for module responsibilities.
VS Code hides generated dependency and cache folders, not research evidence.

## Public pilot draft

The public synthetic suite in `datasets/pilot.json` contains nine eligible unapproved cases (62 sentences) and an empty held case marker, not measured results. The React preview reads the same source. Run `shruti validate --suite datasets/pilot.json` to check schema and coverage; this does not independently verify sentence meaning. Held scripts and identifier values must remain excluded.

## Repository boundaries

This repository deliberately does not contain beta names, preview URLs, participant credentials, borrowed voices, private provider configuration, unreviewed pilot materials, or audio. Do not share restricted beta materials. Follow organizer terms before releasing any results, clips, logs or settings; use the public wording “Sarvam's latest TTS model.” All claims must distinguish synthetic test fixtures, automated transcript screens, and human-reviewed actual speech.

## Beyond the hackathon

The blueprint's moderated public repository, multi-user authentication, Postgres/Supabase, hosted workers, validated learned breath models, model marketplace, and CI-driven large-scale benchmarking are future deployment/infrastructure work. The private local foundation uses the existing React/Vite + Python + SQLite stack to keep the build free and reliable. Real Beta Tester findings require authorized free-credit synthesis, verified transcripts, matched consenting human recordings, repeated tests and independent human judgment.

## License

MIT for this repository's original code. Third-party service terms and model/audio rights are separate.
