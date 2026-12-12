#!/usr/bin/env bash
set -euo pipefail
cd /build
devices=wp2
if [[ "${1:-}" == "--experimental-wp1" ]]; then
  devices=wp1-research
elif [[ $# -ne 0 ]]; then
  echo "Usage: build.sh [--experimental-wp1]" >&2
  exit 2
fi
flags="-O2 -Wno-error=unused-command-line-argument -matomics -mbulk-memory -DNDEBUG -DG_DISABLE_ASSERT -D_GNU_SOURCE -sASYNCIFY=1 -pthread -sPROXY_TO_PTHREAD=1 -sFORCE_FILESYSTEM -sALLOW_TABLE_GROWTH -sINITIAL_MEMORY=512MB -sWASM_BIGINT -sMALLOC=mimalloc -sEXPORT_ES6=1 -sMODULARIZE=1 -sASYNCIFY_IMPORTS=ffi_call_js"
emconfigure /qemu/configure --static --target-list=arm-softmmu --with-devices-arm="$devices" \
  --cpu=wasm32 --cross-prefix= --without-default-features --without-default-devices \
  --enable-system --enable-tcg --enable-tcg-interpreter --with-coroutine=fiber --disable-werror \
  --disable-docs --disable-tools --disable-guest-agent --disable-plugins \
  --extra-cflags="$flags" --extra-cxxflags="$flags" \
  --extra-ldflags="-sEXPORTED_RUNTIME_METHODS=getTempRet0,setTempRet0,addFunction,removeFunction,FS,ENV"
emmake make -j2 qemu-system-arm

if [[ "$devices" == wp1-research ]]; then
  printf '%s\n' '{"machine":"wp1-startup-probe","experimental":true,"browserControls":2}' > build-profile.json
fi
