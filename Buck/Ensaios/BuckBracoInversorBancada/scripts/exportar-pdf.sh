#!/usr/bin/env bash
# Exporta um deck Nova para PDF com o Chrome (via DevTools Protocol; sem instalar nada):
#   scripts/exportar-pdf.sh demo           → demo.pdf (slides, animações no quadro final)
#   scripts/exportar-pdf.sh demo --notas   → demo-notas.pdf (slides + página de notas)
# Requer o deck já renderizado (quarto render demo.qmd).
set -euo pipefail
deck="${1:?uso: scripts/exportar-pdf.sh <deck sem .qmd> [--notas]}"
CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
cd "$(dirname "$0")/.."

html="$deck.html"; pdf="$deck.pdf"; query=""
if [[ "${2:-}" == "--notas" ]]; then
  pdf="$deck-notas.pdf"; query="&showNotes=separate-page"   # uma página de notas após cada slide
fi
[[ -f "$html" ]] || { echo "renderize antes: quarto render $deck.qmd"; exit 1; }

node scripts/print-pdf.mjs "$html" "$pdf" "$query"
echo "gerado: $pdf"
