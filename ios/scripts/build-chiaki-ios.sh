#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-only
# Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs) scripts/build-chiaki-ios.sh,
# modified on 2026-12-05: bash instead of zsh, iPhone (device) only, no nanopb prefix (Efelingo has no Firebase),
# chiaki-ng is fetched here at the same pin as tv/third-party/fetch-chiaki.sh, and the result is one static library.
#
# Builds chiaki-ng's Remote Play library (libchiaki) for the iPhone (iphoneos arm64), statically. OpenSSL, json-c,
# libevent and miniupnpc are built from source; curl, nanopb, jerasure and gf-complete come from chiaki-ng's
# submodules. Result: ios/chiaki/include/chiaki/*.h and ios/chiaki/lib/libCChiaki.a.
#
# Needs: Xcode, and cmake ninja protobuf (protoc) from Homebrew. Runs on the cloud Mac (.github/workflows/iphone.yml).
set -euo pipefail
cd "$(dirname "$0")/../.."
ROOT="$PWD"
OUT="$ROOT/ios/chiaki"
WORK="$ROOT/ios/build/chiaki-work"
JOBS="${JOBS:-4}"
MIN="16.0"
OPENSSL_VERSION="3.5.4"
JSONC_TAG="json-c-0.18-20240915"
URL=$(sed -n 's/^URL=//p' tv/third-party/fetch-chiaki.sh)
PIN=$(sed -n 's/^PIN=//p' tv/third-party/fetch-chiaki.sh)
MODULES=$(sed -n 's/^MODULES="\(.*\)"/\1/p' tv/third-party/fetch-chiaki.sh)
PROTOC="${PROTOC:-$(command -v protoc)}"
[ -x "$PROTOC" ] || { echo "ERROR: protoc missing (brew install protobuf)" >&2; exit 1; }
export DEVELOPER_DIR="${DEVELOPER_DIR:-$(xcode-select -p)}"

mkdir -p "$WORK/archives"
SRC="$WORK/chiaki"
if [ ! -f "$SRC/.efelingo-ready" ]; then
  rm -rf "$SRC"
  git init -q "$SRC"
  git -C "$SRC" remote add origin "$URL"
  git -C "$SRC" fetch -q --depth 1 origin "$PIN"
  git -C "$SRC" -c advice.detachedHead=false checkout -q --force "$PIN"
  # shellcheck disable=SC2086
  git -C "$SRC" submodule update -q --init --depth 1 $MODULES
  # CouchSubs' patches only; efelingo-windows-host.patch is for building on Windows
  for p in "$ROOT"/tv/third-party/patches/chiaki-*.patch; do
    git -C "$SRC" apply "$p"
    echo "applied $(basename "$p")"
  done
  touch "$SRC/.efelingo-ready"
fi

VENV="$WORK/venv"
if [ ! -x "$VENV/bin/python3" ]; then
  python3 -m venv "$VENV"
  "$VENV/bin/pip" install --quiet protobuf
fi

fetch() {
  local name=$1 url=$2 dir=$3
  [ -d "$WORK/archives/$name" ] && return 0
  curl -fsSL --retry 3 "$url" | tar -xz -C "$WORK/archives"
  mv "$WORK/archives/$dir" "$WORK/archives/$name"
}
fetch openssl "https://github.com/openssl/openssl/releases/download/openssl-$OPENSSL_VERSION/openssl-$OPENSSL_VERSION.tar.gz" "openssl-$OPENSSL_VERSION"
fetch json-c "https://codeload.github.com/json-c/json-c/tar.gz/refs/tags/$JSONC_TAG" "json-c-$JSONC_TAG"
fetch libevent https://codeload.github.com/libevent/libevent/tar.gz/refs/tags/release-2.1.12-stable libevent-release-2.1.12-stable
fetch miniupnp https://codeload.github.com/miniupnp/miniupnp/tar.gz/refs/tags/miniupnpc_2_3_3 miniupnp-miniupnpc_2_3_3

B="$WORK/iphoneos"
PREFIX="$B/prefix"
SYSROOT="$(xcrun --sdk iphoneos --show-sdk-path)"
rm -rf "$B/chiaki" "$B"/build-*
mkdir -p "$B/openssl" "$PREFIX"

# OpenSSL: the libraries only
if [ ! -f "$PREFIX/lib/libcrypto.a" ]; then
  (cd "$B/openssl" && "$WORK/archives/openssl/Configure" ios64-xcrun no-shared no-tests no-module no-async \
     --prefix="$PREFIX" --libdir=lib "-mios-version-min=$MIN" >/dev/null \
   && make -s -j"$JOBS" build_libs >/dev/null && make -s install_dev >/dev/null)
fi

# Homebrew's macOS libraries must not be found: only this prefix and the SDK
common=(-G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_SYSTEM_NAME=iOS -DCMAKE_OSX_SYSROOT="$SYSROOT"
        -DCMAKE_OSX_ARCHITECTURES=arm64 -DCMAKE_OSX_DEPLOYMENT_TARGET=$MIN -DCMAKE_INSTALL_PREFIX="$PREFIX"
        -DCMAKE_PREFIX_PATH="$PREFIX" -DCMAKE_FIND_ROOT_PATH="$PREFIX;$SYSROOT"
        -DCMAKE_FIND_ROOT_PATH_MODE_PROGRAM=NEVER -DCMAKE_FIND_ROOT_PATH_MODE_LIBRARY=BOTH
        -DCMAKE_FIND_ROOT_PATH_MODE_INCLUDE=BOTH -DCMAKE_FIND_ROOT_PATH_MODE_PACKAGE=BOTH
        -DCMAKE_IGNORE_PREFIX_PATH="/opt/homebrew;/usr/local" -DCMAKE_POLICY_VERSION_MINIMUM=3.5
        -DBUILD_SHARED_LIBS=OFF)
dep() {
  local name=$1 src=$2; shift 2
  cmake -S "$src" -B "$B/build-$name" "${common[@]}" "$@" >/dev/null
  cmake --build "$B/build-$name" --target install --parallel "$JOBS" >/dev/null
}
dep json-c "$WORK/archives/json-c" -DBUILD_TESTING=OFF -DBUILD_APPS=OFF -DDISABLE_EXTRA_LIBS=ON -DBUILD_STATIC_LIBS=ON
# pipe2 shows in the SDK but older systems lack it
dep libevent "$WORK/archives/libevent" -DEVENT__LIBRARY_TYPE=STATIC -DEVENT__DISABLE_OPENSSL=ON -DEVENT__DISABLE_MBEDTLS=ON \
  -DEVENT__DISABLE_TESTS=ON -DEVENT__DISABLE_SAMPLES=ON -DEVENT__DISABLE_BENCHMARK=ON -DEVENT__DISABLE_REGRESS=ON \
  -DEVENT__HAVE_PIPE2=0
dep miniupnpc "$WORK/archives/miniupnp/miniupnpc" -DUPNPC_BUILD_STATIC=ON -DUPNPC_BUILD_SHARED=OFF -DUPNPC_BUILD_TESTS=OFF \
  -DUPNPC_BUILD_SAMPLE=OFF

export PKG_CONFIG_LIBDIR="$PREFIX/lib/pkgconfig"
export PKG_CONFIG_PATH=""

# As on the phone (tv/app/src/main/cpp/CMakeLists.txt): interface, command line, sound and FFmpeg off
cmake -S "$SRC" -B "$B/chiaki" "${common[@]}" \
  -DOPENSSL_ROOT_DIR="$PREFIX" -DOPENSSL_USE_STATIC_LIBS=ON \
  -DPROTOC="$PROTOC" \
  -DPython3_EXECUTABLE="$VENV/bin/python3" -DPYTHON_EXECUTABLE="$VENV/bin/python3" \
  -DCHIAKI_ENABLE_GUI=OFF -DCHIAKI_ENABLE_CLI=OFF -DCHIAKI_ENABLE_TESTS=OFF \
  -DCHIAKI_ENABLE_FFMPEG_DECODER=OFF -DCHIAKI_ENABLE_PI_DECODER=OFF -DCHIAKI_LIB_ENABLE_OPUS=OFF \
  -DCHIAKI_ENABLE_SPEEX=OFF -DCHIAKI_ENABLE_SETSU=OFF -DCHIAKI_ENABLE_STEAMDECK_NATIVE=OFF \
  -DCHIAKI_ENABLE_STEAM_SHORTCUT=OFF -DCHIAKI_ENABLE_BOREALIS=OFF \
  -DUSE_NGHTTP2=OFF -DUSE_LIBIDN2=OFF -DCURL_ZSTD=OFF -DCURL_BROTLI=OFF -DCURL_USE_LIBPSL=OFF -DCURL_USE_LIBSSH2=OFF \
  -DUSE_LIBRTMP=OFF -DCURL_DISABLE_LDAP=ON -DCURL_USE_OPENSSL=ON >/dev/null
cmake --build "$B/chiaki" --target chiaki-lib --parallel "$JOBS" >/dev/null

rm -rf "$OUT"
mkdir -p "$OUT/include" "$OUT/lib" "$B/libs"
cp -R "$SRC/lib/include/chiaki" "$OUT/include/"
cp -R "$B/chiaki/lib/include/chiaki/"* "$OUT/include/chiaki/" 2>/dev/null || true
find "$B/chiaki" -name "*.a" -exec cp {} "$B/libs/" \;
cp "$PREFIX/lib/libcrypto.a" "$PREFIX/lib/libssl.a" "$PREFIX/lib/libjson-c.a" "$PREFIX/lib/libevent.a" \
   "$PREFIX/lib/libminiupnpc.a" "$B/libs/"
libtool -static -o "$OUT/lib/libCChiaki.a" "$B"/libs/*.a 2>&1 | grep -v "has no symbols" || true

# every piece must be for the iPhone (platform 2 = IOS)
platforms=$(otool -l "$OUT/lib/libCChiaki.a" | awk '/platform/ {print $2}' | sort -u | tr '\n' ' ')
[ "$platforms" = "2 " ] || { echo "ERROR: wrong platform in libCChiaki.a: $platforms" >&2; exit 1; }
ls -la "$OUT/lib"
echo "chiaki for iPhone is ready: $OUT"
