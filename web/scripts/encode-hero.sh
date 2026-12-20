#!/usr/bin/env bash
# Encodes the landing hero video for scroll scrubbing: a keyframe every 6 frames so that
# seeking backwards and forwards stays smooth, no audio, moov atom first.
# Usage: scripts/encode-hero.sh path/to/source.mp4
set -euo pipefail
src="$1"
out="$(dirname "$0")/../public/media"
mkdir -p "$out"
common=(-an -c:v libx264 -preset slow -pix_fmt yuv420p -g 6 -keyint_min 6 -sc_threshold 0 -movflags +faststart)
ffmpeg -v error -y -i "$src" -vf "scale=1280:-2" -crf 26 "${common[@]}" "$out/hero-720.mp4"
ffmpeg -v error -y -i "$src" -vf "scale=854:-2" -crf 27 "${common[@]}" "$out/hero-480.mp4"
ffmpeg -v error -y -i "$src" -frames:v 1 -vf "scale=1280:-2" -q:v 4 "$out/hero-poster.jpg"
ls -l "$out"
