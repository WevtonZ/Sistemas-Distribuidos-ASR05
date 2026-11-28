import random

# essas sao todas as operacoes que sao validas no servidor.
OPERACOES = [
    "soma",
    "desvio_padrao_variancia",
    "z_score",
    "converter_base"
]


def gerar_requisicoes(n, seed=42):
    """
    gera n requisições aleatórias. cada uma tem um vetor de 1 a 300 inteiros entre 0 e 100
    e pede todas as operações. com a mesma seed sai sempre a mesma lista, então
    todas as versões (single e multithread) processam exatamente as mesmas requisições.
    """
    rng = random.Random(seed) # gerador próprio pra não depender do estado global do random
    reqs = []
    for _ in range(n):
        qtd_vals = rng.randint(1, 300)
        dados = [rng.randint(0, 100) for _ in range(qtd_vals)]
        reqs.append({"dados": dados, "operacoes": list(OPERACOES)})
    return reqs


if __name__ == '__main__':
    import json
    print(json.dumps(gerar_requisicoes(3), indent=1)[:2000])
