# Atividade ASR05 — Cliente-Servidor Multithread

Extensão da [ASR04](https://github.com/WevtonZ/Sistemas-Distribuidos-ASR04). O servidor recebe um vetor de números e uma lista de operações, processa e devolve o resultado em JSON. As operações continuam as mesmas da ASR04:

| Operação | O que faz |
|---|---|
| `soma` | soma de todos os valores |
| `desvio_padrao_variancia` | variância e desvio padrão populacionais |
| `z_score` | padroniza cada valor em relação à média |
| `converter_base` | converte cada inteiro para binário e hexadecimal |

Nesta atividade, o servidor e o cliente ganharam versões **multithread**, a geração de requisições ficou automática e foi feito um experimento comparando o desempenho das versões single-threaded e multithread, rodando na **AWS EC2**.

## Arquitetura

### Servidor multithread (`multiserver.py`)

```
thread principal                          threads de trabalho
────────────────                          ───────────────────
loop:
  conn = accept()        ─┐
  req  = recv_all(conn)   │ recebe a requisição
  Thread(atender,        ─┘
         conn, req).start() ───────────►  atender(conn, req):
  (volta pro accept)                        res = processar(req)
                                            conn.sendall(res)
                                            conn.close()
```

A thread principal aceita a conexão e recebe a requisição dentro dela. Em seguida, dispara uma thread nova para executá-la e já volta a aceitar o próximo cliente. A função `processar()` é **importada do `server.py`**, então o comportamento funcional é idêntico ao da versão single-threaded.

### Cliente multithread (`multiclient.py`)

```
para cada requisição i:
  Thread(enviar, i, req, servidor).start()  ──►  enviar():
                                                   conecta, envia req
                                                   espera a resposta
                                                   resultados[i] = resposta
join() em todas as threads
```

Antes de fazer cada requisição, o cliente cria uma thread nova, que envia a requisição e espera a resposta. Os destinos são usados em round-robin, o que permite enviar requisições para **mais de um servidor**:
`--servers ip1:5679,ip2:5679`.

### Versões single-threaded

- `server.py`: o servidor da ASR04, que atende uma requisição por vez.
- `client.py`: o cliente da ASR04 (vetor fixo). Com `--auto N`, gera N requisições aleatórias e envia **em sequência**.

### Protocolo

Cada requisição usa uma conexão TCP. O cliente envia o JSON e fecha o lado de escrita (`shutdown(SHUT_WR)`). O servidor lê até o EOF, responde e fecha a conexão.

Na ASR04 havia um único `recv(4096)`, que **cortava mensagens maiores que 4 KB**. A resposta do `z_score` + `converter_base` para 300 números passa disso. Esse problema foi corrigido no `rede.py` (`recv_all`), que é usado pelas duas versões.

### Geração de requisições (`gerador.py`)

`gerar_requisicoes(n, seed)` gera n requisições. Cada uma tem um vetor de 1 a 300 inteiros entre 0 e 100 e pede todas as operações. Como a seed é fixa, **todas as versões processam exatamente as mesmas requisições**.

### Arquivos

| Arquivo | Conteúdo |
|---|---|
| `constCS.py` | portas (5678 = ST, 5679 = MT), backlog, timeout, IP do servidor (`SERVER_IP`) |
| `rede.py` | `recv_all` e `enviar_requisicao` (envio + espera da resposta + latência) |
| `server.py` | servidor single-threaded e as operações (`processar`) |
| `multiserver.py` | servidor multithread |
| `client.py` | cliente single-threaded (manual ou `--auto N`, sequencial) |
| `multiclient.py` | cliente multithread (uma thread por requisição) |
| `gerador.py` | gerador de requisições aleatórias |
| `experimento.py` | experimento de desempenho e checagem funcional |
| `aws/servidor.sh` | sobe/para os dois servidores na EC2 servidor |
| `aws/cliente.sh` | roda o experimento na EC2 cliente |

Usa só a biblioteca padrão do Python 3, sem dependências.

## Como rodar

### Localmente

```bash
python3 server.py            # terminal 1 (porta 5678)
python3 multiserver.py       # terminal 2 (porta 5679)

python3 client.py --port 5678          # requisição da ASR04, servidor ST
python3 client.py --port 5679          # mesma requisição, servidor MT (saída idêntica)
python3 client.py --auto 1000          # 1000 requisições em sequência
python3 multiclient.py -n 1000         # 1000 requisições em paralelo
python3 experimento.py --host localhost -n 1000 -r 5
```

### Na AWS EC2 (1 instância servidor + 1 instância cliente)

1. Crie **2 instâncias EC2** Ubuntu na **mesma região/VPC**, por exemplo t3.micro.
2. No **Security Group da instância servidor**, adicione uma regra de entrada **TCP 5678–5679** com origem no Security Group da instância cliente (ou no IP privado dela). A porta 22 (SSH) já vem liberada.
3. Nas duas instâncias:
   ```bash
   git clone https://github.com/WevtonZ/Sistemas-Distribuidos-ASR05.git
   cd Sistemas-Distribuidos-ASR05
   ```
4. **Na EC2 servidor:**
   ```bash
   ./aws/servidor.sh          # sobe server.py (5678) e multiserver.py (5679) e mostra o IP privado
   ./aws/servidor.sh status   # confere se estão rodando (logs em logs/)
   ```
5. **Na EC2 cliente** (use o IP privado mostrado no passo anterior):
   ```bash
   ./aws/cliente.sh <ip-privado-do-servidor> -n 1000 -r 5
   ```
   A tabela aparece no terminal e também é salva em `resultados.csv` (todas as rodadas) e `resultados.md` (resumo).
6. No fim, rode `./aws/servidor.sh parar` na EC2 servidor e **desligue as instâncias**.

Os scripts aumentam o limite de arquivos abertos (`ulimit -n 4096`), porque o cliente multithread abre uma conexão por thread, todas ao mesmo tempo. Pelo mesmo motivo, os servidores usam `listen(1024)`.

## Experimento

**O que é medido:** o tempo para enviar, processar e receber a resposta de N requisições (as mesmas em todas as configurações), a vazão (req/s) e a latência de cada requisição (média e p95). Antes das medições há um aquecimento. Cada configuração roda R vezes, intercaladas, e a tabela mostra média ± desvio.

| # | Servidor | Cliente | Corresponde a |
|---|---|---|---|
| 1 | single-threaded | sequencial | versão da ASR04 (requisições automatizadas) |
| 2 | multithread | sequencial | multithreading só no servidor |
| 3 | multithread | multithread | multithreading nos dois lados |
| 4 | single-threaded | multithread | extra: multithreading só no cliente |

O `experimento.py` também **compara as respostas** de todas as configurações e confirma que são idênticas, ou seja, que o comportamento funcional não mudou.

### Resultados na AWS — cenário 1: mesma região

Ambiente: 2 instâncias **t3.micro** (2 vCPUs, 1 GB) na região **us-east-1 (N. Virginia)**, mesma VPC, comunicação pelo IP privado. Python 3.14.4. N = 1000 requisições por rodada, R = 5 repetições, seed = 42. Executado em 28/11/2026.

| Configuração | Tempo total (s) | Req/s | Latência média (ms) | Latência p95 (ms) | Speedup vs. 1 | Falhas |
|---|---:|---:|---:|---:|---:|---:|
| 1. ST server + cliente sequencial | 1.181 ± 0.052 | 847.8 | 1.18 | 1.59 | 1.00x | 0 |
| 2. MT server + cliente sequencial | 1.318 ± 0.021 | 758.7 | 1.32 | 1.72 | 0.90x | 0 |
| 3. MT server + cliente multithread | 0.843 ± 0.004 | 1186.7 | 259.76 | 466.99 | 1.40x | 0 |
| 4. ST server + cliente multithread | 0.762 ± 0.219 | 1377.6 | 207.60 | 347.49 | 1.55x | 0 |

Checagem funcional: todas as configurações devolveram respostas idênticas (5000 requisições por configuração, 0 falhas).

### Resultados na AWS — cenário 2: regiões diferentes

Ambiente: o mesmo servidor t3.micro em **us-east-1 (N. Virginia)** e o cliente t3.micro em **us-west-2 (Oregon)**, comunicando pelo **IP público** do servidor. Python 3.14.4. N = 1000, R = 5, seed = 42. Executado em 28/11/2026.

| Configuração | Tempo total (s) | Req/s | Latência média (ms) | Latência p95 (ms) | Speedup vs. 1 | Falhas |
|---|---:|---:|---:|---:|---:|---:|
| 1. ST server + cliente sequencial | 118.372 ± 0.196 | 8.4 | 118.37 | 128.03 | 1.00x | 0 |
| 2. MT server + cliente sequencial | 118.791 ± 0.389 | 8.4 | 118.78 | 129.02 | 1.00x | 0 |
| 3. MT server + cliente multithread | 1.126 ± 0.218 | 914.0 | 458.48 | 706.49 | 105.16x | 0 |
| 4. ST server + cliente multithread | 0.932 ± 0.188 | 1105.0 | 371.06 | 520.04 | 126.95x | 0 |

Checagem funcional: todas as configurações devolveram respostas idênticas (5000 requisições por configuração, 0 falhas).

### Comparação entre os cenários

| Configuração | Mesma região (s) | Entre regiões (s) | Speedup na mesma região | Speedup entre regiões |
|---|---:|---:|---:|---:|
| 1. ST server + cliente sequencial | 1.181 | 118.372 | 1.00x | 1.00x |
| 2. MT server + cliente sequencial | 1.318 | 118.791 | 0.90x | 1.00x |
| 3. MT server + cliente multithread | 0.843 | 1.126 | 1.40x | 105.16x |
| 4. ST server + cliente multithread | 0.762 | 0.932 | 1.55x | 126.95x |

Com os clientes sequenciais, o tempo total foi 100 vezes maior entre regiões (de ~1,2 s para ~118 s). Com o cliente multithread, o tempo total quase não mudou (de 0,84 s para 1,13 s).

### Teste local de referência

Cliente e servidor na mesma máquina (16 CPUs, Python 3.14.4), N = 500, R = 3. Sem latência de rede, este teste foi usado apenas para validar o funcionamento:

| Configuração | Tempo total (s) | Req/s | Latência média (ms) | Speedup vs. 1 |
|---|---:|---:|---:|---:|
| 1. ST server + cliente sequencial | 0.252 ± 0.013 | 1985.0 | 0.50 | 1.00x |
| 2. MT server + cliente sequencial | 0.314 ± 0.018 | 1597.0 | 0.63 | 0.80x |
| 3. MT server + cliente multithread | 0.230 ± 0.001 | 2175.7 | 72.19 | 1.10x |
| 4. ST server + cliente multithread | 0.185 ± 0.004 | 2703.3 | 47.12 | 1.36x |

Checagem funcional: todas as configurações devolveram respostas idênticas.

### Análise

- **Multithreading só no servidor (2 vs. 1):** com o cliente sequencial, há no máximo uma requisição em andamento por vez, então o servidor não tem requisições para executar em paralelo. A criação de uma thread por requisição só acrescenta custo. Na mesma região, a configuração 2 foi 10% mais lenta que a 1 (1,318 s contra 1,181 s). Entre regiões, as duas ficaram equivalentes (118,8 s contra 118,4 s).
- **Multithreading no cliente (3 vs. 1):** o cliente multithread mantém várias requisições em andamento ao mesmo tempo, e o tempo de rede de cada uma (conexão, envio e espera da resposta) se sobrepõe ao das outras. Na mesma região, a configuração 3 foi 1,40x mais rápida que a 1 (0,843 s contra 1,181 s). Entre regiões, foi 105x mais rápida (1,126 s contra 118,372 s).
- **Efeito da latência de rede:** entre regiões, cada requisição sequencial levou em média 118 ms, quase todo esse tempo de espera de rede (a conexão TCP e o envio da requisição somam cerca de duas idas e voltas de ~60 ms). O cliente sequencial acumula essa espera nas 1000 requisições. O cliente multithread espera pelas 1000 ao mesmo tempo. Na mesma região, a espera de rede é de cerca de 1 ms e o tempo total depende principalmente do processamento, por isso o ganho foi menor.
- **GIL do Python:** as operações do servidor (`statistics`, z-score, conversão de base) usam só CPU. Com o GIL, as threads do servidor não executam esse processamento em paralelo. O multithreading reduz o tempo de espera de E/S, mas não o tempo de processamento.
- **Servidor ST com cliente MT (4):** foi a configuração mais rápida nos dois cenários (1,55x e 127x), mas com a maior variação na mesma região (±0,219 s). Como cada requisição exige pouco processamento, o servidor single-threaded atende rápido, e as conexões que chegam ao mesmo tempo esperam na fila do `listen`. O servidor multithread tem o custo adicional de criar 1000 threads, que disputam o GIL e as 2 vCPUs da t3.micro. Essa configuração é um extra; a comparação pedida no enunciado é entre 1, 2 e 3.
- **Latência por requisição e tempo total:** no cliente multithread, a latência média de cada requisição aumenta (260 ms na mesma região e 458 ms entre regiões), porque todas as requisições disputam o servidor ao mesmo tempo. O tempo total do lote, que é a métrica pedida no enunciado, diminui.
