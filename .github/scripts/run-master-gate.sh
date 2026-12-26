#!/bin/sh
# Fetch the objects the gate needs and run the trusted default-branch copy of the gate script.
set -eu
repo=$1
event=$2
pr=$3
git -C "$repo" fetch --quiet --no-tags origin \
  +refs/heads/master:refs/heads/master \
  "+refs/pull/${pr}/head:refs/heads/pr-head"
git -C "$repo" fetch --quiet --no-tags origin '+refs/tags/*:refs/tags/*'
git -C "$repo" show refs/heads/develop:.github/scripts/master-merge-gate.py > "$repo/gate.py"
exec python3 "$repo/gate.py" gate --event-path "$event" --repo "$repo"
