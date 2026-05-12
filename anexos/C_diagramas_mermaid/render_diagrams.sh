#!/usr/bin/env sh
# Requiere @mermaid-js/mermaid-cli (npm i -g @mermaid-js/mermaid-cli)
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
OUT="$DIR/out"
mkdir -p "$OUT"
for f in "$DIR"/*.mmd; do
  base=$(basename "$f" .mmd)
  mmdc -i "$f" -o "$OUT/${base}.png" -b transparent
done
echo "Diagramas en $OUT"
