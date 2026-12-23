## Python

- Poetry owns the environment and dependencies; Python 3.10+ comes from pyenv, Poetry from pipx.
  Use `poetry add [--group dev] <package>` and `poetry run ...`, never `pip install`, the system
  interpreter or a hand-made venv. Commit `poetry.lock` together with `pyproject.toml`.
- Changing a package index is a supply-chain decision: ask first. An index is HTTPS, has an
  explicit priority and never carries credentials in a file.
- Layout: `src/<package>/` and `tests/`. Tool settings live in `pyproject.toml`; do not repeat
  them on the command line.
- Type-hint public functions.
- Once the package has layers, declare them in `[tool.importlinter]` with a `layers` and an
  `acyclic_siblings` contract. The gate then runs `lint-imports`, which also sees imports inside
  functions but not dynamic ones.
- Broken interpreter, wrong Python or a misplaced environment: use the `python-env` skill.
