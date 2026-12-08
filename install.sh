#!/usr/bin/env bash
set -euo pipefail
usage() { printf 'Usage: bash install.sh <skills-directory> [skill-name ...]\nWithout names, install all five skills. Existing paths are never overwritten.\n'; }
if [[ $# -eq 0 ]]; then usage; exit 2; fi
if [[ $1 == -h || $1 == --help ]]; then usage; exit 0; fi
base="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
target=$1; shift
all=(review-thesis-integrity review-thesis-evidence-audit review-thesis-crosschapter-consistency review-masters-thesis-blind review-thesis-system-audit)
if [[ $# -eq 0 ]]; then set -- "${all[@]}"; fi
for skill in "$@"; do
  case "$skill" in
    review-thesis-integrity|review-thesis-evidence-audit|review-thesis-crosschapter-consistency|review-masters-thesis-blind|review-thesis-system-audit) ;;
    *) printf 'Unknown skill: %s\n' "$skill" >&2; exit 2;;
  esac
  [[ -f "$base/skills/$skill/SKILL.md" ]] || { echo "Missing skill: $skill" >&2; exit 1; }
  [[ ! -e "$target/$skill" && ! -L "$target/$skill" ]] || { echo "Refusing to overwrite: $target/$skill" >&2; exit 1; }
done
# Check duplicate names before writing anything.
if [[ $(printf '%s\n' "$@" | sort -u | wc -l | tr -d ' ') != "$#" ]]; then echo 'Duplicate skill names' >&2; exit 2; fi
mkdir -p "$target"
for skill in "$@"; do
  mkdir "$target/$skill"
  cp -R "$base/skills/$skill/." "$target/$skill/"
done
printf 'Installed %s skill(s) into %s\n' "$#" "$target"
