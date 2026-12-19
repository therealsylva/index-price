#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")/.."
unset PYTHONOPTIMIZE
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
python3 native-rc4/prepare_rc4.py "$work/wire"
node native-rc4/verify_current.mjs "$work/wire"
if [[ ${1:-} == --verify ]]; then exit 0; fi
[[ ${1:-} == --apply ]] || exit 2
# Keep the original lock and recovery marker compatible with interrupted runs.
exec 8>/run/blackbook-dec14.lock
flock -n 8
apply=(/usr/local/bin/node "$PWD/native-rc4/apply_rc4.mjs" "$work/wire")
"${apply[@]}"

resume=/run/blackbook-dec14-resume-maker
if systemctl is-active --quiet blackbook-maker.service; then
  touch "$resume"
  systemctl stop blackbook-maker.service
fi
"${apply[@]}" --apply
systemctl restart blackbook-api.service
curl -fsS --retry 40 --retry-delay 2 --retry-connrefused http://127.0.0.1:3000/ready >/dev/null
"${apply[@]}" | tee "$work/plan"
grep -F '"markets":37,"changes":[]' "$work/plan" >/dev/null
if [[ -f "$resume" ]]; then systemctl start blackbook-maker.service; rm -f "$resume"; fi
echo "Current RC4 release verified across 37 markets"
