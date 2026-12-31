#!/usr/bin/env bash
# Local Turkish/English speech-to-text for Hermes via Telegram's TinyASR.
#   setup.sh           fetch + build + configure (safe to re-run)
#   setup.sh --revert  restore Hermes' local whisper and remove the files
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
HH="${HERMES_HOME:-$HOME/.hermes}"
HERMES="$(command -v hermes || echo "$HH/hermes-agent/.hermes/bin/hermes")"
DIR="$HH/tinyasr"
REV=c2e03f26442ab2e4b9e14c3919a85eede2f86d84

if [ "${1:-}" = "--revert" ]; then
  "$HERMES" config set stt.provider local
  "$HERMES" config unset stt.providers.tinyasr || true
  rm -rf "$DIR"; exit 0
fi

for tool in git curl ffmpeg python3 gzip; do
  command -v "$tool" >/dev/null || { echo "tinyasr: '$tool' is required" >&2; exit 1; }
done
mkdir -p "$DIR/models"
# The repo ships >1 GB of models for every language: fetch only the sources and the four we use.
MODELS="tr-az.tzf en-ru-uk.tzf silero_vad.onnx tinylid.bin"
if [ "$(git -C "$DIR/src" rev-parse HEAD 2>/dev/null)" != "$REV" ]; then
  rm -rf "$DIR/src"  # also clears locks left by an interrupted fetch
  git init -q "$DIR/src"
  git -C "$DIR/src" remote add origin https://github.com/dkaraush/tinyasr.git
  git -C "$DIR/src" sparse-checkout set --no-cone /Cargo.toml /src/ /include/ $(printf '/models/%s.gz ' $MODELS)
  git -C "$DIR/src" fetch -q --depth 1 --filter=blob:none origin "$REV"
  git -C "$DIR/src" checkout -q FETCH_HEAD
fi

if ! command -v cargo >/dev/null; then  # private toolchain, nothing installed system-wide
  export RUSTUP_HOME="$DIR/rust/rustup" CARGO_HOME="$DIR/rust/cargo"
  [ -x "$CARGO_HOME/bin/cargo" ] || curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --no-modify-path
  PATH="$CARGO_HOME/bin:$PATH"
fi
(cd "$DIR/src" && CARGO_TARGET_DIR="$DIR/src/target" cargo rustc --release --features c-api --lib --crate-type cdylib)

for m in $MODELS; do
  gzip -dc "$DIR/src/models/$m.gz" > "$DIR/models/$m"
done
cp "$HERE/transcribe.py" "$DIR/"

set_key() { "$HERMES" config set --force "stt.providers.tinyasr.$1" "$2"; }
set_key type command
PY=/usr/bin/python3  # stdlib only; avoid Hermes' disposable venvs
[ -x "$PY" ] || PY="$(command -v python3)"
set_key command "$PY '$DIR/transcribe.py' {input_path} auto {output_path}"
set_key timeout 120
"$HERMES" config set stt.provider tinyasr
