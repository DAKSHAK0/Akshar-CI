#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/pip install -q -e .
npm ci --ignore-scripts --no-audit --no-fund
export AKSHAR_CHROME="$(node -e "require('@sparticuz/chromium').executablePath().then(console.log)")"
exec .venv/bin/akshar demo
