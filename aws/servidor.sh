#!/bin/bash
# Roda na EC2 SERVIDOR: sobe o servidor single-threaded (porta 5678) e o
# multithread (porta 5679) em segundo plano, com logs em logs/.
#
# Uso:  ./aws/servidor.sh          # sobe os dois servidores
#       ./aws/servidor.sh parar    # derruba os dois
#       ./aws/servidor.sh status   # mostra se estão rodando
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p logs

ST_PORT="${ST_PORT:-5678}"
MT_PORT="${MT_PORT:-5679}"

parar() {
    for nome in server multiserver; do
        if [ -f "logs/$nome.pid" ]; then
            pid=$(cat "logs/$nome.pid")
            # o servidor trata SIGTERM como ctrl+C e imprime quantas requisições atendeu
            kill -TERM "$pid" 2>/dev/null && echo "parado $nome.py (pid $pid)" || true
            rm -f "logs/$nome.pid"
        fi
    done
}

status() {
    for nome in server multiserver; do
        if [ -f "logs/$nome.pid" ] && kill -0 "$(cat "logs/$nome.pid")" 2>/dev/null; then
            echo "$nome.py rodando (pid $(cat "logs/$nome.pid"))"
        else
            echo "$nome.py parado"
        fi
    done
}

ip_privado() {
    local token
    token=$(curl -sf -m 2 -X PUT "http://169.254.169.254/latest/api/token" \
        -H "X-aws-ec2-metadata-token-ttl-seconds: 60") || return 1
    curl -sf -m 2 -H "X-aws-ec2-metadata-token: $token" \
        "http://169.254.169.254/latest/meta-data/local-ipv4"
}

case "${1:-subir}" in
    parar)  parar; exit 0 ;;
    status) status; exit 0 ;;
    subir)  ;;
    *) echo "Uso: $0 [subir|parar|status]" >&2; exit 1 ;;
esac

parar >/dev/null  # se já tinha algum rodando, reinicia
sleep 1

# o cliente multithread abre muitas conexões ao mesmo tempo
ulimit -n 4096 2>/dev/null || ulimit -n "$(ulimit -Hn)"

nohup python3 -u server.py --port "$ST_PORT" > logs/server.log 2>&1 &
echo $! > logs/server.pid
nohup python3 -u multiserver.py --port "$MT_PORT" > logs/multiserver.log 2>&1 &
echo $! > logs/multiserver.pid
sleep 1
status

IP=$(ip_privado || hostname -I | awk '{print $1}')
echo
echo "IP privado desta instância: $IP"
echo "Na EC2 cliente rode:  ./aws/cliente.sh $IP"
echo "(o Security Group desta instância precisa liberar TCP $ST_PORT-$MT_PORT vindo do cliente)"
