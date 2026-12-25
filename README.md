# Shruti (श्रुति)

*A little bird that listens carefully.*

Shruti Studio is a local-first speech quality assurance workspace for building controlled test cases and investigating whether Indian-language synthesized speech preserves critical information. The product foundation is fully offline; the separate research engine is designed for controlled provider experiments. It uses Sarvam's latest TTS model and Saaras verbatim transcription; deterministic typed extraction screens the transcript, and independent human listening determines whether the speech itself was correct. It is not a voice-agent product, a clinical tool, a speech certification service, or an accuracy claim about any model.

**Current status:** executable offline product (project management, paired script drafting, deterministic text checks, SQLite persistence and private report export); no live synthesis, independent listener results, or model-performance claims have been recorded in the public repository. The organizer's preview instructions and model/voice identifiers are private and not included. Audio, transcript evidence, reviewer records, private corpus, credentials, and run metadata are excluded from Git.

## What the product foundation does

- Create named projects and save fictional test cases with baseline and variant scripts, exact expected values and role anchors.
- Generate draft ASCII/Devanagari digit representations without an LLM, or write custom variants.
- Run script checks and compare manually supplied transcripts, with matches, potential mismatches and unresolved outcomes visible side by side.
- Save checks persistently in SQLite and export a private JSON project report. Offline comparisons are never counted as live speech evidence.
- Start the entire product without API credentials, billing, private model configuration or an external database.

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

Open **http://127.0.0.1:8766/**. The launcher builds the React frontend when Node.js/npm is installed, then serves it together with the Python API on one loopback origin. Select an eligible draft case, use a baseline/variation or paste fictional text, confirm the fictional-data checkbox, and run the typed offline check. The result and history persist in `private/workspace.sqlite3`. The Runs & Audio tab reads the separate local evidence ledger and plays actual saved clips only, while the report downloads the real aggregate. Choose **My projects** for the existing editable project library. No model or key prompt appears. Use `run_shruti.bat --html` or `sh run_shruti.sh --html` to use the Python project library without Node.js.

For frontend development, `npm --prefix web ci` then `npm --prefix web run dev` opens a design-only Vite preview. It intentionally cannot mutate local evidence. To exercise the real checker, run `npm --prefix web run build` then `shruti workspace --frontend web/dist`. Do not relax Host/Origin/CSRF checks or expose the local server to the internet.

When you are ready for the separate research stage, stop Studio and run `run_shruti.bat --research` (Windows) or `sh run_shruti.sh --research` (macOS/Linux). Only this explicit path prompts for private model configuration and enables the gated local research console. No API call occurs merely on startup.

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

Use `shruti setup-local` to initialize the public synthetic starter, then `shruti console` to open the loopback-only workspace at http://127.0.0.1:8766. It includes an overview, local corpus inventory, protocol, aggregate evidence dashboard and separate blind listening workspace. The results view can download aggregate JSON without raw audio, model/voice identifiers, transcripts or API keys; inspect it before sharing. Independent pilot review and human judgment remain required. It has no external fonts or browser network requests by default. To enable the explicitly approved first live pair use `shruti console --allow-live --private-config private/runtime.env`; the private configuration contains organizer-assigned identifiers, not secrets. Enter your API key in the masked field directly, never paste your entire environment file. The key stays in process memory for up to 30 minutes and is cleared after the attempt. The first pair runs only after independent review and explicit free-credit confirmation. Do not expose the console to the internet, reverse proxy or tunnel. The console is a local tool, not a security boundary between different people sharing the same computer.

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

The static, responsive project page is in `docs/index.html`. It contains an offline illustrative example only: no real API requests, private settings, raw evidence or credentials. Preview locally with `python -m http.server 8080 --bind 127.0.0.1 --directory docs`, then visit `http://127.0.0.1:8080/`. To publish using GitHub Pages, choose **Deploy from a branch**, `main`, `/docs` in repository Settings → Pages. Do not publish `private/`, expose the live local console, or put an API key in static files. The local research console is the only browser interface for actual experiments; Studio is the offline product workspace. Do not expose either local server publicly.

## Build order

1. Product frontend: Studio projects, cases and comparison views.
2. Backend: typed draft validation and deterministic checking.
3. Data and server: local versioned SQLite and loopback HTTP, no external database or fees.
4. Provider integration: connect the existing separately gated Sarvam research engine to Studio after the offline foundation is validated; independent review, free-credit authorization and real listening remain required.
5. Deployment: public informational website on GitHub Pages and locally executable Studio. Public live backend deployment requires separate access control, quota governance and organizer permission; do not publish the private API or credentials.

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

## License

MIT for this repository's original code. Third-party service terms and model/audio rights are separate.
