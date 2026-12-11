# Contributing to Akshar CI

Use Python 3.12 and a fresh checkout on Linux. From the repository root:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
python -m playwright install --with-deps chromium firefox webkit
akshar doctor
akshar demo
```

Use a topic branch for each change. Keep the legacy demonstration stable and include a focused regression test for any corrected behavior. If a screenshot shifts, inspect the candidate at the affected viewport and explain the difference. Include a failing example and a clean control when adding a diagnostic. Label suspected causes and include the supporting measurement.

Run the local checks before opening a pull request:

```sh
ruff check src tests
ruff format --check src tests
mypy src
python -m coverage run --source=akshar -m pytest -q
python -m coverage report -m
akshar demo --browser firefox --out out/firefox
akshar demo --browser webkit --out out/webkit
```

Document configuration or report format changes. Corpus additions should include the text, intended property, a reason to test it and linguistic review status. Record provenance and redistribution terms for new fonts.

In the PR, explain the user-visible effect, list the checks you ran and note any remaining gaps. Share only sanitized screenshots and reports. See [CI](docs/ci.md), [architecture](docs/architecture.md) and [security](docs/security.md).
