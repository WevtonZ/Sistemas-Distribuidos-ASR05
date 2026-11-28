#!/bin/bash
# Roda na EC2 CLIENTE: executa o experimento contra os servidores da EC2 servidor.
#
# Uso:  ./aws/cliente.sh <ip-privado-do-servidor> [opções do experimento.py]
# Ex.:  ./aws/cliente.sh 172.31.10.20 -n 1000 -r 5
set -euo pipefail
cd "$(dirname "$0")/.."

SERVER_IP="${1:-}"
if [ -z "$SERVER_IP" ]; then
    echo "Uso: $0 <ip-privado-do-servidor> [-n 1000] [-r 5] [--seed 42]" >&2
    exit 1
fi
shift

# uma thread = um socket aberto; com N=1000 o limite padrão (1024) fica no limite
ulimit -n 4096 2>/dev/null || ulimit -n "$(ulimit -Hn)"

exec python3 -u experimento.py --host "$SERVER_IP" "$@"
