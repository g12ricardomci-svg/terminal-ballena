#!/usr/bin/env bash
# Abre la oficina virtual 3D (zinkxx/agent-office): muestra tus sesiones y sub-agentes
# de Claude Code en vivo. Solo lee ~/.claude, escucha en 127.0.0.1 y no gasta tokens.
# Requiere Node.js 22+ y git. Uso: bash .claude/oficina-3d.sh
set -euo pipefail
DIR="${AGENT_OFFICE_DIR:-$HOME/agent-office}"
if [ ! -d "$DIR/.git" ]; then
  git clone --depth 1 https://github.com/zinkxx/agent-office.git "$DIR"
fi
cd "$DIR"
[ -d node_modules ] || npm install --no-audit --no-fund
echo "Oficina 3D en http://127.0.0.1:5174  (Ctrl+C para cerrar)"
exec npm start
