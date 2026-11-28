from socket  import *
from threading import Thread, Lock
from constCS import SERVER_HOST, PORT_MT, BACKLOG
from rede import recv_all
from server import processar # mesmas operações do servidor single-threaded (ASR04)
import argparse, json, signal


"""
	versão multithread do servidor.

	arquitetura (como visto em aula):
	  - a thread principal aceita a conexão e recebe a requisição dentro dela;
	  - ao receber a requisição, dispara uma thread nova que executa a operação,
	    manda a resposta e fecha a conexão;
	  - enquanto isso a thread principal já volta pro accept() e pega o próximo cliente.

	o processar() é importado do server.py, então o comportamento funcional
	é idêntico ao da versão single-threaded.
"""

atendidas = 0
lock_contador = Lock() # várias threads mexem no contador ao mesmo tempo


def atender(conn, req):
	# roda numa thread separada: processa a requisição e responde
	global atendidas
	try:
		res = processar(req)
		conn.sendall(json.dumps(res).encode('utf-8'))
		with lock_contador:
			atendidas += 1
	except Exception as e:
		print(f"Erro ao processar requisição {e}", flush=True)
	finally:
		conn.close() # fechar a conexao


def init_server(port=PORT_MT):
	server_socket = socket(AF_INET, SOCK_STREAM)
	server_socket.setsockopt(SOL_SOCKET, SO_REUSEADDR, 1)
	server_socket.bind((SERVER_HOST, port))
	server_socket.listen(BACKLOG)
	print(f"servidor multithread escutando em {SERVER_HOST}:{port}", flush=True)
	try:
		while True:
			conn, addr = server_socket.accept() # thread principal: aceita a conexao
			try:
				data = recv_all(conn) # thread principal: recebe a requisição
				if not data:
					conn.close()
					continue
				req = json.loads(data.decode('utf-8'))
			except Exception as e:
				print(f"Erro ao receber requisição de {addr}: {e}", flush=True)
				conn.close()
				continue

			# dispara uma thread nova pra executar a requisição
			Thread(target=atender, args=(conn, req), daemon=True).start()
	except KeyboardInterrupt:
		print("encerrando servidor com ctrel+C")
	finally:
		server_socket.close()
		print(f"\nFechando socket e liberando porta ({atendidas} requisições atendidas)")


def encerrar(signum, frame):
	# kill (SIGTERM, usado pelo aws/servidor.sh) encerra igual ao ctrl+C
	raise KeyboardInterrupt


if __name__ == '__main__':
	signal.signal(signal.SIGTERM, encerrar)
	parser = argparse.ArgumentParser(description='servidor multithread')
	parser.add_argument('--port', type=int, default=PORT_MT)
	init_server(parser.parse_args().port)
