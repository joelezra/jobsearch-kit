#!/usr/bin/env bash
# One-shot setup for the job-search kit.
set -euo pipefail
cd "$(dirname "$0")"

echo "→ installing python deps"
python3 -m pip install -r requirements.txt

[ -f criteria.yaml ]  || { cp criteria.example.yaml  criteria.yaml;  echo "→ created criteria.yaml  (edit it, or let the agent interview you)"; }
[ -f master_cv.yaml ] || { cp master_cv.example.yaml master_cv.yaml; echo "→ created master_cv.yaml (the agent fills this best)"; }

echo
echo "Done. Next:"
echo "  • JobStreet : install Browserbase 'browse', run 'browse env local --auto-connect', log into JobStreet in that Chrome"
echo "  • Then open this folder in Claude Code and say: \"interview me and start my job search\""
echo "  • Or run scripts manually — see README.md"
