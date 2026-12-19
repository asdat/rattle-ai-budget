#!/bin/sh
set -eu
mkdir -p build
sed '/^#\[total\]$/d; /^    ensures .*}$/d' budget/src/lib.rt > build/budget.rs
rustc --edition 2024 --crate-type lib -C overflow-checks=yes --emit mir build/budget.rs -o build/budget.mir
