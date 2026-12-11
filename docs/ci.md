# Continuous integration

## Review a change in this repository

The rendering workflow runs on pushes and pull requests. Each job installs one of Chromium, Firefox and WebKit on Ubuntu 24.04. In each browser the demo should find zero control changes and the five deliberate differences. The Chromium job also runs the Python test suite, coverage, Ruff and mypy.

For pull requests the workflow checks out the base SHA separately and installs its package in an isolated environment. It records reference images from that revision, then checks the proposed merge against them on the same runner. Review changes to browser versions, inventory or configuration before accepting a new baseline. On the first migration from v0.1, the original renderer lacks the new manifest fields. That one comparison runs the new renderer against both corpora and cannot independently test changes to the renderer itself.

On the Actions run summary, download **akshar-render-reports-chromium**, **akshar-render-reports-firefox** or **akshar-render-reports-webkit**. Each contains the control and injected folders plus review on pull requests that reached comparison. Open `report.html` locally. Use `report.json` for structured findings, `report.xml` for JUnit and `report.sarif` for a SARIF viewer. Setup failures may prevent report creation.

## Check another application

Prepare an approved baseline using the same browser, package and runner environment. Store approved snapshots in a reviewed branch or restore them from a trusted build. The following example checks out a static application from the PR, then retrieves the approved directory independently from the PR base. Replace the action ref with the exact published commit you reviewed. For dynamic apps, start the server and wait for readiness before the comparison.

```yaml
name: Hindi checkout
on: pull_request
permissions:
  contents: read
jobs:
  review:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.base.sha }}
          path: approved-source
          sparse-checkout: baselines/chromium
          persist-credentials: false
      - uses: DAKSHAK0/Akshar-CI@main
        with:
          baseline: approved-source/baselines/chromium
          config: akshar.config.yml
          browser: chromium
          artifact: hindi-checkout-chromium
```

The action accepts optional `css` for a candidate stylesheet. Choose a unique artifact name per invocation. Use GitHub-hosted Linux runners and authorized test data. The action runs the configured application in the job's network environment. Keep deployment credentials out of PR jobs and review reports for sensitive content before sharing.

## Docker

Build from the repository root. Set write permissions on the mounted results directory for UID 10001, or run with your own unprivileged UID and a writable home.

```sh
docker build -t akshar-ci .
mkdir -p out
docker run --rm --shm-size=1g --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD/out:/work/out" akshar-ci demo --browser firefox
```

The image includes all three Playwright engines. Use a separate approved baseline per browser and runtime.

## Release on GitHub

Run **Publish verified release** manually from `main` and enter a new stable tag, for example `v1.0.0`. The workflow repeats the browser matrix, tests, builds the wheel and source distribution, checks the installed version and runs the Docker demo. Only the final publication job has repository write permissions. It targets the verified commit and attaches the distributions and browser reports to the GitHub release. External package registry publication requires separate owner approval.

Alternatively create a new branch named `publish/v1.0.0` at the reviewed main commit for that version. Only the branch creation event starts the release. Publication checks that the target still equals the head of main and that the version matches the wheel.

### Python package publication

The GitHub release includes the wheel, source distribution and a separate Chromium extension ZIP. Run the Python publication workflow from the current tip of `main`. Enter a stable tag such as `v1.1.0`, or leave the version blank for the latest release. Keep **Publish** unchecked to validate. Creating a fresh branch such as `verify-pypi/v1.1.0-check` at current main also validates the latest release without uploading to PyPI.

The selected release must have been created by GitHub Actions. Its tag and release target must identify the same commit in main's history, with a successful release workflow for that revision. The job checks both SHA-256 digests and runs Twine on the published wheel and source distribution. New commits on main do not change these files. A fix merged after a release requires a new release to reach package users.

For the first upload, the project owner must configure a [pending trusted publisher](https://pypi.org/manage/account/publishing/) for project `akshar-ci`, owner `DAKSHAK0`, repository `Akshar-CI`, workflow `pypi.yml`, environment `pypi`. Protect that GitHub environment with required reviewers. After owner approval, run **Verify and optionally publish Python distributions** on main and enable the Publish checkbox. No stored PyPI token is required.
