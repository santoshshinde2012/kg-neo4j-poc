# scripts

Helper scripts for the repository itself: they make the sample files, take the real runs that the docs show, copy
those outputs into the docs and draw the figures. None of them is part of the installed package (`src/kg_poc`).

Run Python scripts from the repository root with `uv run python scripts/<name>.py`, and shell scripts as
`./scripts/<name>.sh`. They import each other as top-level modules (`import localenv`, `from visuals import figures`);
pytest and mypy are configured with `scripts` on their path (`pythonpath` and `mypy_path` in `pyproject.toml`), so no
test edits `sys.path`.

## Naming

- `<verb>_<subject>.py` or `.sh`, in snake_case: `capture_`, `make_`, `render_`, `sync_`, `check_`, `restore_`.
- `capture_*` runs the real system and saves its output (shell script) or screenshots (`*_browser.py`).
- `sync_*` copies saved output into a guide; a test fails when a guide drifts from the saved output.
- `make_*` writes sample inputs with reproducible bytes; `*_builders.py` hold their shared builders.
- `visuals/` is a package: the drawing kit (palette, icons, canvas, fonts) and one module per set of figures.

## What is here

| Group | Scripts |
| --- | --- |
| Capture a real run | `capture_walkthrough.sh`, `capture_flow.sh`, `capture_one_pdf.sh`, `capture_readme_evidence.sh`, `capture_sign_in.sh` |
| Neo4j Browser screenshots | `capture_walkthrough_browser.py`, `capture_flow_browser.py`, `capture_one_pdf_browser.py` |
| Copy saved output into the docs | `sync_walkthrough.py`, `sync_flow.py`, `sync_one_pdf.py`, `sync_sign_in.py` |
| Write the step guides | `flow_steps.py` (the builder), `flow_steps_content.py` (the words), `flow_views.py` (which Neo4j view each step shows) |
| Sample inputs | `make_sample_files.py`, `make_docint_samples.py`, `make_flow_step_sample.py`, `make_one_pdf_sample.py`, `make_one_pdf_pages_image.py`, `docint_builders.py`, `docint_pdf_builders.py` |
| Draw figures | `render_diagrams.py`, `render_snapshots.py`, `render_release_graph.py`, `render_walkthrough_document.py`, `render_walkthrough_terminals.py`, `visuals/` |
| Sign in the demo users | `sign_in_probe.py` (device logins, questions through the HTTP API, a group change as the administrator), `keycloak_browser.py` (fills the Keycloak login page; the capture and the integration tests only) |
| Look at one step or one input | `flow_probe.py`, `one_pdf_probe.py`, `walkthrough_trace.py`, `view_counts.py` (what a Browser view draws) |
| Checks and drills | `check_mermaid.sh`, `restore_drill.sh`, `section_checklist.py` (is every section complete) |
| Shared | `localenv.py` (reads the environment, then `.env`, as `run.sh` does), `browser_style.py` (the one Neo4j Browser style, and its GraSS files) |

## Shell script conventions

Every shell script starts with `#!/usr/bin/env bash`, a comment that says what it does and what it changes, and
`set -uo pipefail`. The capture scripts leave out `-e` on purpose: a command that exits non-zero (a declined question,
a failed gate) is recorded in the saved output instead of stopping the run. The other scripts use `set -euo pipefail`.

## Where images go

`docs/images/` holds the shared figures. Each page that has its own captures also has a folder of the same name
(`walkthrough/`, `flow/`, `one-pdf/`). The one-PDF figures (`one-pdf-*-light/dark.svg` and `.png`) are written into
`docs/images/one-pdf/`, next to that page's screenshots; `visuals/output.py` decides the folder from the figure name.
