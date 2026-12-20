#!/usr/bin/env bash
# Keep Rust's own LLVM and libraries in its own relocatable sysroot.
set -euo pipefail
prefix=$1
work=$2
jobs=$3
scripts=$(cd "$(dirname "$0")" && pwd)
version=1.82.0
bindgen=0.69.5
mkdir -p "$work"
if [[ -z ${RUST_SYSROOT:-} ]]; then
    export RUSTUP_HOME="$work/rustup"
    rustup toolchain install "$version" --profile minimal --component rust-src,rustfmt --no-self-update
    RUST_SYSROOT=$(rustup run "$version" rustc --print sysroot)
fi
export PATH="$RUST_SYSROOT/bin:$PATH"
[[ $(rustc --version | cut -d' ' -f2) == "$version" ]] || { echo "Expected Rust $version" >&2; exit 1; }
test -f "$RUST_SYSROOT/lib/rustlib/src/rust/library/core/src/lib.rs"

# Compile the CLI with its published lockfile and runtime loading of libclang.
crate="bindgen-cli-$bindgen"
curl -fLsS --retry 4 "https://static.crates.io/crates/bindgen-cli/$crate.crate" -o "$work/$crate.crate"
(cd "$work" && echo "15712870dbb0b31da9d8827128b99765c1ac01e10b92bf2a7dcbc8e20a2628bd  $crate.crate" | sha256sum -c -)
tar -xf "$work/$crate.crate" -C "$work"
export CARGO_TARGET_DIR="$work/target"
cargo build --release --locked --jobs "$jobs" --manifest-path "$work/$crate/Cargo.toml"

dest="$prefix/libexec/rust"
mkdir -p "$prefix/bin" "$dest/bin" "$dest/share/doc" "$prefix/licenses"
cp -a "$RUST_SYSROOT/lib" "$dest/"
cp -a "$RUST_SYSROOT/share/doc/"{rust,rustfmt} "$dest/share/doc/"
for tool in rustc rustdoc rustfmt; do
    install -m 755 "$RUST_SYSROOT/bin/$tool" "$dest/bin/$tool"
    ln -sfn "../libexec/rust/bin/$tool" "$prefix/bin/$tool"
done
install -m 644 "$work/$crate/LICENSE" "$prefix/licenses/bindgen-LICENSE"
install -m 755 "$work/target/release/bindgen" "$prefix/libexec/bindgen"
install -m 755 "$scripts"/{bindgen,gki-make,gki-check} "$prefix/bin/"
