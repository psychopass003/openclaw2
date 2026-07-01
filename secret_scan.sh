#!/usr/bin/env bash
# Optional guard: wire this up as .git/hooks/pre-commit (see README) to
# refuse a commit if something that looks like a live credential is staged.
# This is a safety net, not a substitute for keeping secrets out of the
# repo in the first place.
set -euo pipefail

PATTERN='(AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)'

if git diff --cached | grep -EIq "$PATTERN"; then
  echo "Refusing commit: staged changes look like they contain a credential." >&2
  echo "Remove it and store it as an HF Space Secret instead." >&2
  exit 1
fi

echo "No obvious secrets found in staged changes."
