#!/bin/sh
# Fetches chiaki-ng at the commit CouchSubs uses and applies the patches in patches/ to it: CouchSubs' own, and
# efelingo-windows-host.patch, which lets the build run on a Windows machine.
# The tree is not kept in git (see .gitignore). Run it once before the first phone build; a second run
# on a ready tree changes nothing.
set -eu
cd "$(dirname "$0")"

URL=https://github.com/chiaki-ng/chiaki-ng.git
PIN=0c4a45df0cae2af2ba2daef84e881850b07038a3
DIR=chiaki-ng
# Only what the phone build needs; the other submodules belong to switched-off features
# (Switch interface, tests, Steam tools, oboe audio, which oboe-stub replaces).
MODULES="third-party/nanopb third-party/jerasure third-party/gf-complete third-party/curl"

if [ -f "$DIR/.efelingo-ready" ] && [ "$(git -C "$DIR" rev-parse HEAD)" = "$PIN" ]; then
	echo "chiaki-ng is ready at $PIN"
	exit 0
fi

if [ ! -d "$DIR/.git" ]; then
	git init -q "$DIR"
	git -C "$DIR" remote add origin "$URL"
fi
# the patches have Unix line ends; the tree must keep them too
git -C "$DIR" config core.autocrlf false
git -C "$DIR" fetch -q --depth 1 origin "$PIN"
git -C "$DIR" -c advice.detachedHead=false checkout -q --force "$PIN"
git -C "$DIR" reset -q --hard "$PIN"
# files a patch adds would make a second apply fail
git -C "$DIR" clean -q -fdx
git -C "$DIR" submodule update --init --depth 1 $MODULES

# chiaki-nanopb-prefix.h is not applied: CouchSubs adds it only to its iOS and Mac builds
for patch in patches/*.patch; do
	echo "applying $patch"
	git -C "$DIR" apply "../$patch"
done
touch "$DIR/.efelingo-ready"
echo "chiaki-ng is ready at $PIN"
