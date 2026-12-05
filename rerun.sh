#!/usr/bin/env bash
# Reruns the Margin Physical results and builds the site: ./rerun.sh, then open http://localhost:8765
set -euo pipefail
cd "$(dirname "$0")"
python3 -m pip install -q numpy scipy matplotlib pytest
python3 -m pytest tests/test_physical.py tests/test_physical_suite.py -q
python3 physical/make_reference.py
python3 -m physical.make_suite
python3 physical/make_page.py
python3 regrade.py 2>/dev/null || true
python3 app/export_static.py --out site
python3 -m http.server 8765 -d site
