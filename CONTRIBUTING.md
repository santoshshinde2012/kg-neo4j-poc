# Contributing

Thanks for taking a look. This is a small proof of concept, so the bar is simple: keep it clear, keep it tested, and
keep every gate green.

## Setup

```bash
./run.sh up        # Neo4j in Docker, waits for the health check
./run.sh test      # ruff, ruff format --check, mypy --strict, unit tests, integration tests
uvx pre-commit install                      # optional: lint, format and type checks on commit
uvx pre-commit install --hook-type pre-push # optional: unit tests on push
```

## Conventions

- **Layers.** `domain/` has no infrastructure imports. Core code depends on `ports.py`, never on an adapter.
  `composition.py` is the only module that names concrete classes.
- **Extension over edits.** A new reader, validation rule, passage store, release gate or fault is a new class plus
  one registration. See "Extending it" in the README.
- **Contracts.** A new adapter must pass the matching suite in `tests/contracts/`.
- **Cypher.** Statements are constants. Values travel only as parameters; node labels and relationship types never come
  from input.
- **Data.** Sample data stays made up. No real brands, products or manuals.
- **Writing.** American spelling, plain words, no em-dashes.

## Pull requests

CI runs on pull requests and on manual dispatch only. It runs the same checks as `./run.sh test`, with Neo4j as a
service container. Please run `./run.sh test` locally first.
