#!/usr/bin/env sh
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cmake -S "$script_dir" -B "$script_dir/build-linux" -DCMAKE_BUILD_TYPE=Release
cmake --build "$script_dir/build-linux" --parallel

printf '%s\n' "Built: $script_dir/build-linux/DinklepackLauncher"
printf '%s\n' "Icon:  $script_dir/build-linux/DinklepackLauncher.png"
