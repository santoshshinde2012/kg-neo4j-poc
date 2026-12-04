# Contributing

Thanks for taking a look. This is a small proof of concept, so the bar is simple: keep it clear, keep it tested, and
keep every gate green. Everyone taking part agrees to the [Code of Conduct](CODE_OF_CONDUCT.md).

## Read first

- [The use case](docs/use-case.md): the problem, the invented data, the demo questions and the release story.
- [README](README.md) and the [project reference](docs/reference.md): the workflow, quick start, commands, configuration and the production readiness table.
- [Design notes](docs/design-notes.md) and [operations guide](docs/operations.md): why it looks this way, and how to run it.

## Setup

```bash
./run.sh verify    # the whole POC from a clean slate: check, unit, up, seed, demo, health, offline demo, integration
uvx pre-commit install                      # optional: lint, format, type and secret checks on commit
uvx pre-commit install --hook-type pre-push # optional: unit tests on push
```

## Conventions

- **Layers.** `domain/` has no infrastructure imports. Core code depends on `ports.py`, never on an adapter.
  `composition.py` and the modules in `wiring/` are the only ones that name concrete classes.
- **Extension over edits.** A new reader, validation rule, passage store, release gate or fault is a new class plus
  one registration. See "Extending it" in the [project reference](docs/reference.md#extending-it).
- **Contracts.** A new adapter must pass the matching suite in `tests/contracts/`.
- **Tests.** `tests/unit/` tests the code, `tests/docs/` keeps the docs, figures and saved outputs true to it (links, paths,
  counts, generated pages), and `tests/integration/` needs the throwaway Neo4j container. `./run.sh unit` runs the first two.
  Tests marked `models` load the real local models and skip when they are missing; run `./run.sh models test` after a
  change to the embedder, the re-ranker or name masking.
- **Cypher.** Statements are constants. Values travel only as parameters; node labels and relationship types never come
  from input.
- **Data.** Sample data stays made up. No real brands, products or manuals.
- **Writing.** American spelling, plain words, no em-dashes.
- **Docstrings.** Every module, class, method and function in `src/` has a Google-style docstring (a short summary line,
  then detail when it helps). `ruff` enforces it for `src/` with `convention = "google"`; tests and scripts are exempt.
- **Figures.** Draw them in code so they can be regenerated: `scripts/render_diagrams.py` and
  `scripts/render_release_graph.py` use the kit in `scripts/visuals/` (one palette, Tabler icons, Inter text outlined
  into paths, a 4 px grid) and write light and dark SVG plus a 2x PNG. No title in the image, no text on connectors,
  short labels inside cards. Ask for an icon by concept key (`scripts/visuals/concepts.py`): one icon means one thing in
  every figure, and `tests/docs/test_figures.py` checks that, that each figure is in the docs in light and dark, and that
  the committed SVGs equal what the code draws. Terminal snapshots come from real output via `scripts/render_snapshots.py`.
- **Mermaid.** The docs use code-made figures for every flow, state and sequence diagram, because Mermaid draws text on
  its arrows and this project keeps arrows free of text. If you still add a Mermaid block, do not draw the same diagram
  twice, and check it with `scripts/check_mermaid.sh`.
- **Docs.** A new command goes in `./run.sh help`, `docs/cli.md`, the Commands table in docs/reference.md and, if it changes operations,
  `docs/operations.md`. `tests/docs/test_docs.py` and `tests/docs/test_docs_accuracy.py` fail on a broken link, an unknown command or flag,
  a missing file, a gate, status or setting the code does not have, or output that no longer matches a saved run.
  `docs/walkthrough.md` embeds the real output saved by `scripts/capture_walkthrough.sh` (it resets the demo data);
  if a command's output changes, rerun the script and update the page, and `tests/docs/test_walkthrough.py` will tell
  you what is stale. `docs/sign-in-walkthrough.md` works the same way with `scripts/capture_sign_in.sh` (it needs
  Keycloak, resets the demo data, and puts the one-PDF state back at the end). `docs/README.md` is the index: a new page under `docs/` must be linked there, and
  `tests/docs/test_docs_index.py` checks every relative link and anchor. `docs/configuration.md` must name every
  environment variable (`tests/docs/test_configuration_reference.py`).

## Pull requests

CI (`.github/workflows/ci.yml`) runs only `./run.sh check` and `./run.sh unit` on Linux, with no Docker, so the local
check is still the full gate. Before opening a pull request, run

```bash
./run.sh verify
```

It resets the demo data, runs every stage (checks, unit tests with a coverage minimum, Neo4j up, seed, demo, health,
offline demo, integration tests) and prints a PASS/FAIL table with timings. Please include that table in the
pull request description. For a quicker loop while you work, `./run.sh test` runs the checks, unit tests and
integration tests without touching the demo data.

### Dependency and security checks

Before a release, audit the pinned dependencies and scan the source (neither tool is a project dependency, so `uvx`
runs them on demand):

```bash
uv export --no-dev --no-hashes -o /tmp/requirements.txt
uvx pip-audit -r /tmp/requirements.txt --no-deps
uvx bandit -q -r src -ll
```

`ruff` already applies the bandit rules (`S`) on every `./run.sh check`. Note each release in
[CHANGELOG.md](CHANGELOG.md).
