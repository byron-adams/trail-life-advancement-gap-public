#!/usr/bin/env bash
# Offline tests on synthetic data only.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -v
