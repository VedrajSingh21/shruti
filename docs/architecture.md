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
