from constCS import CLIENT_HOST, PORT_ST
from rede import enviar_requisicao
from gerador import gerar_requisicoes, OPERACOES
import argparse, json, time


def execute(data, operations, host=CLIENT_HOST, port=PORT_ST):
    # mesma interface da ASR04: manda os dados e as operações, devolve a resposta
    try:
        resposta, _ = enviar_requisicao(host, port, {"dados": data, "operacoes": operations})
        return resposta
    except Exception as e:
        print(f"deu o erro {e}")
        return None


def rodar_sequencial(reqs, host, port):
    """
    cliente single-threaded: manda as requisições uma de cada vez, sempre esperando
    a resposta da anterior antes de mandar a próxima.
    retorna uma lista com {"resposta", "latencia", "erro"} na mesma ordem de reqs.
    """
    resultados = []
    for req in reqs:
        try:
            resposta, latencia = enviar_requisicao(host, port, req)
            resultados.append({"resposta": resposta, "latencia": latencia, "erro": None})
        except Exception as e:
            resultados.append({"resposta": None, "latencia": None, "erro": repr(e)})
    return resultados


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='cliente single-threaded')
    parser.add_argument('--host', default=CLIENT_HOST)
    parser.add_argument('--port', type=int, default=PORT_ST)
    parser.add_argument('--auto', type=int, metavar='N',
                        help='gera N requisições aleatórias e manda em sequência')
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()

    if args.auto:
        reqs = gerar_requisicoes(args.auto, args.seed)
        inicio = time.perf_counter()
        resultados = rodar_sequencial(reqs, args.host, args.port)
        total = time.perf_counter() - inicio
        falhas = sum(1 for r in resultados if r["erro"])
        print(f"{len(reqs)} requisições em sequência para {args.host}:{args.port}: "
              f"{total:.3f} s ({len(reqs)/total:.1f} req/s), {falhas} falhas")
    else:
        data = [10, 20, 30, 30, 45, 50] # dados
        ans = execute(data, OPERACOES, args.host, args.port)
        print(json.dumps(ans, indent=4, ensure_ascii=False))
