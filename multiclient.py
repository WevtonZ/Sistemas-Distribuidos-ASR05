from threading import Thread
from constCS import CLIENT_HOST, PORT_MT
from rede import enviar_requisicao
from gerador import gerar_requisicoes
import argparse, time

"""
	versão multithread do cliente.

	cada requisição é enviada por uma thread diferente: antes de fazer a requisição
	o cliente cria uma thread nova, que manda a requisição e fica esperando a resposta.
	assim todas as requisições vão em paralelo, e dá pra mandar pra mais de um
	servidor ao mesmo tempo (os destinos são usados em round-robin).
"""


def enviar(i, req, host, port, resultados):
	# corpo de cada thread: manda uma requisição e guarda a resposta na posição i
	try:
		resposta, latencia = enviar_requisicao(host, port, req)
		resultados[i] = {"resposta": resposta, "latencia": latencia, "erro": None}
	except Exception as e:
		resultados[i] = {"resposta": None, "latencia": None, "erro": repr(e)}


def rodar_multithread(reqs, destinos):
	"""
	manda todas as requisições em paralelo, uma thread por requisição.
	destinos = lista de (host, port). retorna os resultados na mesma ordem de reqs.
	"""
	resultados = [None] * len(reqs) # cada thread escreve só na sua posição, não precisa de lock
	threads = []
	for i, req in enumerate(reqs):
		host, port = destinos[i % len(destinos)]
		t = Thread(target=enviar, args=(i, req, host, port, resultados))
		threads.append(t)
		t.start()
	for t in threads:
		t.join() # espera todas as respostas chegarem
	return resultados


def parse_servers(texto):
	# "ip1:5679,ip2:5679" -> [("ip1", 5679), ("ip2", 5679)]
	destinos = []
	for item in texto.split(','):
		host, _, port = item.strip().rpartition(':')
		destinos.append((host, int(port)))
	return destinos


if __name__ == "__main__":
	parser = argparse.ArgumentParser(description='cliente multithread')
	parser.add_argument('--servers', default=f'{CLIENT_HOST}:{PORT_MT}',
	                    help='lista host:porta separada por vírgula (padrão: %(default)s)')
	parser.add_argument('-n', type=int, default=1000, help='quantidade de requisições')
	parser.add_argument('--seed', type=int, default=42)
	args = parser.parse_args()

	destinos = parse_servers(args.servers)
	reqs = gerar_requisicoes(args.n, args.seed)

	inicio = time.perf_counter()
	resultados = rodar_multithread(reqs, destinos)
	total = time.perf_counter() - inicio

	falhas = [r["erro"] for r in resultados if r["erro"]]
	print(f"{len(reqs)} requisições em paralelo para {args.servers}: "
	      f"{total:.3f} s ({len(reqs)/total:.1f} req/s), {len(falhas)} falhas")
	if falhas:
		print("primeira falha:", falhas[0])
