"""
	funções de rede usadas pelo cliente e pelos servidores.

	protocolo: uma requisição por conexão TCP.
	  cliente -> manda o JSON da requisição e fecha o lado de escrita (shutdown SHUT_WR)
	  servidor -> lê até o EOF, processa, manda o JSON da resposta e fecha a conexão
	  cliente -> lê até o EOF

	na ASR04 era um recv(4096) só, o que corta mensagens maiores que 4 KB
	(a resposta do z_score + converter_base pra 300 números passa disso fácil).
"""
import json
import time
from socket import socket, AF_INET, SOCK_STREAM, SHUT_WR

from constCS import TIMEOUT


def recv_all(conn):
	"""lê da conexão até o outro lado fechar (EOF)."""
	partes = []
	while True:
		bloco = conn.recv(65536)
		if not bloco:
			break
		partes.append(bloco)
	return b''.join(partes)


def enviar_requisicao(host, port, payload):
	"""manda uma requisição e espera a resposta. retorna (resposta, latencia_em_segundos)."""
	inicio = time.perf_counter()
	client_socket = socket(AF_INET, SOCK_STREAM)
	client_socket.settimeout(TIMEOUT)
	try:
		client_socket.connect((host, port))
		client_socket.sendall(json.dumps(payload).encode('utf-8'))
		client_socket.shutdown(SHUT_WR) # avisa o servidor que a requisição acabou
		resposta_bytes = recv_all(client_socket)
	finally:
		client_socket.close()

	if not resposta_bytes:
		raise ConnectionError('servidor fechou a conexão sem responder')
	return json.loads(resposta_bytes.decode('utf-8')), time.perf_counter() - inicio
