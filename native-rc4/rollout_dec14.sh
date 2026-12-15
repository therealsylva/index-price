#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")/.."
unset PYTHONOPTIMIZE
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
python3 tools/update.py --verify
python3 native-rc4/prepare_rc4.py "$work/wire"
node --check native-rc4/apply_rc4.mjs
if [[ ${1:-} == --verify ]]; then exit 0; fi
[[ ${1:-} == --apply ]] || exit 2
exec 8>/run/blackbook-dec14.lock
flock -n 8
backend=/opt/blackbook/index-backend
rev=9ad11cd97cba13ea18c9ac69c44dcfdff010e1e8
git -C "$backend" fetch --no-tags origin main
git -C "$backend" merge-base --is-ancestor "$rev" FETCH_HEAD
git -C "$backend" show "$rev:deploy/native/desk-v2-rollout.sh" >"$work/desk.sh"
apply=(/usr/local/bin/node "$PWD/native-rc4/apply_rc4.mjs" "$work/wire")
"${apply[@]}"
bash "$work/desk.sh" "$rev"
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
echo "December 14 RC4 verified across 37 markets"
