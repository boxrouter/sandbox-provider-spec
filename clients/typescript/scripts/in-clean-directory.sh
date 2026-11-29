#!/usr/bin/env bash
# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
#
# Install one release of this package into a new empty directory, from an empty npm cache, and run a
# script there, so that the script imports exactly what a user installs.
# Usage: in-clean-directory.sh <tarball or name@version> <script.mjs>
set -euo pipefail

release=$1
script=$2
[ -f "$release" ] && release=$(realpath "$release")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp "$script" "$work/check.mjs"
cd "$work"
echo '{"private": true}' >package.json
npm install --cache "$work/npm-cache" --ignore-scripts --no-audit --no-fund --silent "$release"
echo "installed $(node -p 'const p = require("./node_modules/@boxrouter/sandbox-provider-spec-client/package.json"); `${p.name}@${p.version}`')"
node check.mjs
