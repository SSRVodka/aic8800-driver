#!/usr/bin/env bash
# Build in a disposable copy; never install or load modules.
set -euo pipefail

repo_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
if (( $# == 0 )); then
    set -- "/lib/modules/$(uname -r)/build"
fi
jobs=${JOBS:-$(nproc)}
log_dir=${LOG_DIR:-$(mktemp -d "${TMPDIR:-/tmp}/aic8800-build-logs.XXXXXX")}
mkdir -p -- "$log_dir"
log_dir=$(cd -- "$log_dir" && pwd)
work_dir=$(mktemp -d "${TMPDIR:-/tmp}/aic8800-build.XXXXXX")
trap 'rm -rf -- "$work_dir"' EXIT
cp -a -- "$repo_dir/drivers/aic8800" "$work_dir/source"
printf 'Build logs: %s\n' "$log_dir"

for headers in "$@"; do
    headers=$(cd -- "$headers" && pwd -P)
    release=$(make -s -C "$headers" kernelrelease)
    log_file="$log_dir/$release.log"
    printf 'Building %s\n' "$release"
    # Kbuild cleans artifacts from the preceding kernel before each full build.
    if ! { make -C "$headers" M="$work_dir/source" clean &&
           make -C "$work_dir/source" KDIR="$headers" KVER="$release" -j"$jobs"; } >"$log_file" 2>&1; then
        tail -n 80 "$log_file"
        printf 'FAIL: %s (full log: %s)\n' "$release" "$log_file" >&2
        exit 1
    fi
    for module in aic_load_fw/aic_load_fw aic8800_fdrv/aic8800_fdrv; do
        vermagic=$(modinfo -F vermagic "$work_dir/source/$module.ko")
        if [[ $vermagic != "$release "* ]]; then
            printf 'FAIL: unexpected vermagic for %s: %s\n' "$module" "$vermagic" >&2
            exit 1
        fi
    done
    printf 'PASS: %s (both modules and vermagic)\n' "$release"
done
