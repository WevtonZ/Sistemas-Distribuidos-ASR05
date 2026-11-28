"""
	experimento de desempenho: single-threaded vs multithread.

	roda na máquina cliente (na AWS: a EC2 cliente). os dois servidores precisam
	estar rodando na máquina servidor:
	    server.py      -> porta 5678 (single-threaded)
	    multiserver.py -> porta 5679 (multithread)

	configurações medidas (todas com as mesmas N requisições, mesma seed):
	    1. ST server + cliente sequencial    -> versão da ASR04 (tudo single-threaded)
	    2. MT server + cliente sequencial    -> multithreading só no servidor
	    3. MT server + cliente multithread   -> multithreading nos dois lados
	    4. ST server + cliente multithread   -> extra (só o cliente multithread)

	uso:
	    python3 experimento.py --host <ip-do-servidor> -n 1000 -r 5
"""
import argparse, csv, datetime, os, platform, socket, statistics, sys, time

from constCS import CLIENT_HOST, PORT_ST, PORT_MT
from gerador import gerar_requisicoes
from client import rodar_sequencial
from multiclient import rodar_multithread


def percentil(valores, p):
	if not valores:
		return float('nan')
	ordenados = sorted(valores)
	k = min(len(ordenados) - 1, max(0, round(p / 100 * len(ordenados)) - 1))
	return ordenados[k]


def medir(nome, executar, reqs):
	inicio = time.perf_counter()
	resultados = executar(reqs)
	total = time.perf_counter() - inicio
	latencias = [r["latencia"] for r in resultados if r["erro"] is None]
	falhas = [r["erro"] for r in resultados if r["erro"] is not None]
	return {
		"config": nome,
		"tempo_total_s": total,
		"req_por_s": len(reqs) / total,
		"latencia_media_ms": statistics.mean(latencias) * 1000 if latencias else float('nan'),
		"latencia_p95_ms": percentil(latencias, 95) * 1000,
		"falhas": len(falhas),
		"primeira_falha": falhas[0] if falhas else "",
		"respostas": [r["resposta"] for r in resultados],
	}


def checar_servidor(host, port):
	try:
		with socket.create_connection((host, port), timeout=5):
			return True
	except OSError:
		return False


def main():
	parser = argparse.ArgumentParser(description='experimento single-threaded vs multithread')
	parser.add_argument('--host', default=CLIENT_HOST, help='ip do servidor (padrão: %(default)s)')
	parser.add_argument('--st-port', type=int, default=PORT_ST)
	parser.add_argument('--mt-port', type=int, default=PORT_MT)
	parser.add_argument('-n', type=int, default=1000, help='requisições por rodada')
	parser.add_argument('-r', type=int, default=5, help='repetições de cada configuração')
	parser.add_argument('--seed', type=int, default=42)
	parser.add_argument('--sem-extra', action='store_true', help='não roda a configuração 4')
	parser.add_argument('--saida', default='resultados', help='prefixo dos arquivos de saída')
	args = parser.parse_args()

	st = (args.host, args.st_port)
	mt = (args.host, args.mt_port)
	configs = [
		("1. ST server + cliente sequencial", lambda reqs: rodar_sequencial(reqs, *st)),
		("2. MT server + cliente sequencial", lambda reqs: rodar_sequencial(reqs, *mt)),
		("3. MT server + cliente multithread", lambda reqs: rodar_multithread(reqs, [mt])),
	]
	if not args.sem_extra:
		configs.append(("4. ST server + cliente multithread", lambda reqs: rodar_multithread(reqs, [st])))

	for host, port in (st, mt):
		if not checar_servidor(host, port):
			sys.exit(f"não consegui conectar em {host}:{port}. os servidores estão rodando? "
			         f"(na AWS: Security Group liberando TCP {args.st_port}-{args.mt_port}?)")

	reqs = gerar_requisicoes(args.n, args.seed)
	info = {
		"data": datetime.datetime.now().isoformat(timespec='seconds'),
		"cliente": platform.node(),
		"python": platform.python_version(),
		"cpus_cliente": os.cpu_count(),
		"servidor": args.host,
		"n": args.n,
		"repeticoes": args.r,
		"seed": args.seed,
	}
	print("experimento:", ", ".join(f"{k}={v}" for k, v in info.items()), flush=True)

	# aquecimento: abre as primeiras conexões e carrega tudo antes de medir
	aquecimento = gerar_requisicoes(20, args.seed + 1)
	for _, executar in configs:
		executar(aquecimento)

	linhas = []
	referencia = None
	divergencias = []
	for rep in range(1, args.r + 1):
		for nome, executar in configs:
			m = medir(nome, executar, reqs)
			respostas = m.pop("respostas")
			if referencia is None:
				referencia = respostas
			elif respostas != referencia:
				divergentes = sum(1 for a, b in zip(respostas, referencia) if a != b)
				divergencias.append(f"{nome} (rep {rep}): {divergentes} respostas diferentes")
			m["repeticao"] = rep
			linhas.append(m)
			print(f"  rep {rep} | {nome:36s} | {m['tempo_total_s']:8.3f} s | "
			      f"{m['req_por_s']:8.1f} req/s | lat. média {m['latencia_media_ms']:8.2f} ms | "
			      f"falhas {m['falhas']}", flush=True)
			time.sleep(1) # respiro entre as rodadas

	# csv com todas as rodadas
	campos = ["repeticao", "config", "tempo_total_s", "req_por_s", "latencia_media_ms",
	          "latencia_p95_ms", "falhas", "primeira_falha"]
	with open(f"{args.saida}.csv", "w", newline="") as f:
		w = csv.DictWriter(f, fieldnames=campos)
		w.writeheader()
		w.writerows(linhas)

	# resumo em markdown (pronto pra colar no README)
	ref_tempo = None
	tabela = ["| Configuração | Tempo total (s) | Req/s | Latência média (ms) | Latência p95 (ms) | Speedup vs. 1 | Falhas |",
	          "|---|---:|---:|---:|---:|---:|---:|"]
	for nome, _ in configs:
		ms = [l for l in linhas if l["config"] == nome]
		tempos = [l["tempo_total_s"] for l in ms]
		media = statistics.mean(tempos)
		desvio = statistics.stdev(tempos) if len(tempos) > 1 else 0.0
		if ref_tempo is None:
			ref_tempo = media
		tabela.append(
			f"| {nome} | {media:.3f} ± {desvio:.3f} | {statistics.mean(l['req_por_s'] for l in ms):.1f} | "
			f"{statistics.mean(l['latencia_media_ms'] for l in ms):.2f} | "
			f"{statistics.mean(l['latencia_p95_ms'] for l in ms):.2f} | "
			f"{ref_tempo / media:.2f}x | {sum(l['falhas'] for l in ms)} |")

	checagem = ("todas as configurações devolveram respostas idênticas"
	            if not divergencias else "DIVERGÊNCIAS: " + "; ".join(divergencias))
	resumo = "\n".join([
		"Parâmetros: " + ", ".join(f"{k}={v}" for k, v in info.items()),
		"",
		*tabela,
		"",
		f"Checagem funcional: {checagem}.",
	])
	with open(f"{args.saida}.md", "w") as f:
		f.write(resumo + "\n")

	print("\n" + resumo)
	print(f"\nsalvo em {args.saida}.csv e {args.saida}.md")


if __name__ == '__main__':
	main()
