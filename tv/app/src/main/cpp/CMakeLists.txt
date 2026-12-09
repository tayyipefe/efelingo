# SPDX-License-Identifier: AGPL-3.0-only
# Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
# efelingo-play: libchiaki (tv/third-party/chiaki-ng with CouchSubs' patches, see fetch-chiaki.sh) and the Android
# MediaCodec decoder. Only PS5 search, wake, pairing and the picture stream; sound, controller, interface and FFmpeg
# are off. Only the phone build type switches EFELINGO_PLAY on; the other build types get no native library.
cmake_minimum_required(VERSION 3.20)
project(efelingo_play C CXX)

option(EFELINGO_PLAY "Build the PS5 link" OFF)
if(NOT EFELINGO_PLAY)
	return()
endif()

set(CHIAKI_SOURCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../../../../third-party/chiaki-ng" CACHE PATH "chiaki-ng sources")
if(NOT EXISTS "${CHIAKI_SOURCE_DIR}/.efelingo-ready")
	message(FATAL_ERROR "chiaki-ng is missing or unpatched: run tv/third-party/fetch-chiaki.sh first")
endif()
# protoc and a Python with protobuf for chiaki's message format (nanopb), from tv/third-party/fetch-tools.py
set(EFELINGO_TOOLS "${CMAKE_CURRENT_SOURCE_DIR}/../../../../third-party/tools")
if(NOT EXISTS "${EFELINGO_TOOLS}/protoc/bin/protoc.exe" OR NOT EXISTS "${EFELINGO_TOOLS}/venv/Scripts/python.exe")
	message(FATAL_ERROR "build tools are missing: run tv/third-party/fetch-tools.py first")
endif()
set(PROTOC "${EFELINGO_TOOLS}/protoc/bin/protoc.exe" CACHE FILEPATH "" FORCE)
set(PYTHON_EXECUTABLE "${EFELINGO_TOOLS}/venv/Scripts/python.exe" CACHE FILEPATH "" FORCE)

foreach(off CHIAKI_ENABLE_GUI CHIAKI_ENABLE_CLI CHIAKI_ENABLE_TESTS CHIAKI_ENABLE_FFMPEG_DECODER
		CHIAKI_ENABLE_PI_DECODER CHIAKI_LIB_ENABLE_OPUS CHIAKI_ENABLE_SPEEX CHIAKI_ENABLE_SETSU
		CHIAKI_ENABLE_STEAMDECK_NATIVE CHIAKI_ENABLE_STEAM_SHORTCUT CHIAKI_ENABLE_BOREALIS
		BUILD_SHARED_LIBS USE_NGHTTP2 USE_LIBIDN2 CURL_ZSTD CURL_BROTLI CURL_USE_LIBPSL CURL_USE_LIBSSH2
		USE_LIBRTMP CURL_ZLIB)
	set(${off} OFF CACHE STRING "" FORCE)
endforeach()
set(CURL_DISABLE_LDAP ON CACHE BOOL "" FORCE)
# Android has no system OpenSSL, json-c or miniupnpc: chiaki-ng's own recipes build them from source.
foreach(on CHIAKI_LIB_OPENSSL_EXTERNAL_PROJECT CHIAKI_LIB_JSONC_EXTERNAL_PROJECT CHIAKI_LIB_MINIUPNPC_EXTERNAL_PROJECT
		CHIAKI_ENABLE_ANDROID)
	set(${on} ON CACHE STRING "" FORCE)
endforeach()
# CHIAKI_ENABLE_ANDROID also adds chiaki-ng's old Android app (android/app), which looks for oboe. That target is
# never built, so it gets an empty oboe package (oboe-stub/).
set(oboe_DIR "${CMAKE_CURRENT_SOURCE_DIR}/oboe-stub" CACHE PATH "" FORCE)

add_subdirectory("${CHIAKI_SOURCE_DIR}" chiaki EXCLUDE_FROM_ALL)

add_library(efelingo-play SHARED play-jni.c video-decoder.c video-decoder.h)
target_link_libraries(efelingo-play PRIVATE chiaki-lib log mediandk android)
set_target_properties(efelingo-play PROPERTIES C_VISIBILITY_PRESET hidden)
target_compile_options(efelingo-play PRIVATE -Wall)
# 16 KB page devices (Android 15+): LOAD segments aligned to 16 KB. chiaki-ng and OpenSSL are linked statically into
# this library, so only this link decides the alignment.
target_link_options(efelingo-play PRIVATE "-Wl,-z,max-page-size=16384" "-Wl,-z,common-page-size=16384")
