#!/usr/bin/env sh
set -eu

source_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
build_dir=${BUILD_DIRECTORY:-"$source_dir/../build-acore-linux"}
install_dir=${INSTALL_DIRECTORY:-"$source_dir/../server-linux"}
jobs=${BUILD_JOBS:-2}

cmake -S "$source_dir" -B "$build_dir" -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$install_dir" \
    -DWITHOUT_GIT=ON -DSCRIPTS=static -DMODULES=static -DTOOLS_BUILD=none -DBUILD_TESTING=OFF
cmake --build "$build_dir" --target worldserver authserver --parallel "$jobs"
printf '%s\n' "Build complete. Binaries remain in $build_dir/bin; nothing was installed or started."
