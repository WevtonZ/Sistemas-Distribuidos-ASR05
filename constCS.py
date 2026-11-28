import os

PORT_ST = 5678 # porta do servidor single-threaded (server.py)
PORT_MT = 5679 # porta do servidor multithread (multiserver.py)
PORT = PORT_ST # compatibilidade com a ASR04

SERVER_HOST = '0.0.0.0' # aceita toda conexão existente
# ip do servidor visto pelo cliente. na AWS: export SERVER_IP=<ip privado da EC2 servidor>
CLIENT_HOST = os.environ.get('SERVER_IP', 'localhost')

BACKLOG = 1024 # fila de conexões pendentes no listen (o cliente MT abre muitas de uma vez)
TIMEOUT = 30 # segundos que o cliente espera por uma resposta
