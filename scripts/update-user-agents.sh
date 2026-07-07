#!/usr/bin/env bash
# update-user-agents.sh — refresh scripts/user-agents.json
#
# pulls the current top desktop/mobile UA lists from
# github.com/microlinkhq/top-user-agents (actively maintained, updated
# from real browser-share data). run this occasionally to keep
# web-grab.py's UA pool current — stale UAs (old Chrome versions) are
# themselves a bot signal to fingerprinting anti-bot systems.
#
# usage: bash scripts/update-user-agents.sh
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE="https://cdn.jsdelivr.net/gh/microlinkhq/top-user-agents@master/src"
OUT="$DIR/user-agents.json"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

curl -sf "$BASE/desktop.json" -o "$TMP/desktop.json"
curl -sf "$BASE/mobile.json"  -o "$TMP/mobile.json"

python -c "
import json, sys
desktop = json.load(open(sys.argv[1], encoding='utf-8'))
mobile  = json.load(open(sys.argv[2], encoding='utf-8'))
json.dump({'desktop': desktop, 'mobile': mobile}, open(sys.argv[3], 'w', encoding='utf-8'), indent=2)
print(f'wrote {sys.argv[3]}: {len(desktop)} desktop, {len(mobile)} mobile')
" "$TMP/desktop.json" "$TMP/mobile.json" "$OUT"
