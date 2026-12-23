---
name: python-env
description: Repair a broken pyenv or Poetry environment. Use when Poetry picks the wrong interpreter or a virtualenv outside the project, when a standard-library module such as _ctypes, _sqlite3 or _lzma is missing, or when VIRTUAL_ENV or a pyenv shim interferes.
---

# Python environment repair

Look before changing anything: `poetry env info`, `pyenv version`, and `echo "$VIRTUAL_ENV"` in the
user's login shell.

- `VIRTUAL_ENV` set inside `poetry run` is normal. Set in the login shell, it makes Poetry use that
  environment: `unset VIRTUAL_ENV`, and find what sets it.
- Poetry fails on `.pyenv/shims/python` with exit status 127 when pyenv selects `system` and the host
  has only `python3`: `pyenv local <version>` in the project.
- The environment belongs in `.venv/` (`poetry.toml` sets `in-project`). If Poetry made one
  elsewhere, run `poetry env remove --all`, then `poetry install`.
- `pyenv install` can finish without `_bz2`, `_ctypes`, `_curses`, `_lzma`, `_sqlite3` or
  `readline`, and only prints a warning. Such an interpreter is broken: do not work around it.
  1. Install the build prerequisites. This needs the user's approval; on Debian and Ubuntu:
     `build-essential libssl-dev zlib1g-dev libbz2-dev libreadline-dev libsqlite3-dev libncurses-dev
     xz-utils tk-dev libffi-dev liblzma-dev libgdbm-dev libnss3-dev uuid-dev`.
  2. Rebuild that version, also with approval, since other projects may use it:
     `pyenv uninstall -f <version> && pyenv install <version> && pyenv local <version>`.
  3. Recreate the environment:
     `poetry env remove --all && poetry env use "$(pyenv which python)" && poetry install`.
  4. Check it: `poetry run python -c 'import bz2, ctypes, curses, lzma, readline, sqlite3'`.
- Do not fall back to the system Python, a hand-made venv or `pip install`.
