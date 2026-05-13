# RPA — Portal da Transparência: Remunerações de Servidores

Robô em Python que baixa, processa e resume os dados de remuneração de servidores públicos do Poder Executivo Federal a partir do [Portal da Transparência](https://portaldatransparencia.gov.br).

---

## Instalação

```bash
# 1. Clone o repositório
git clone https://github.com/seu-usuario/rpa-portal-transparencia.git
cd rpa-portal-transparencia

# 2. (Opcional) Crie um ambiente virtual
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

# 3. Instale as dependências
pip install -r requirements.txt
```

---

## Execução

```bash
python main.py --mes <MES> --ano <ANO>
```

**Exemplo** — baixar e resumir os dados de janeiro de 2024:

```bash
python main.py --mes 1 --ano 2024
```

**Parâmetros:**

| Parâmetro    | Obrigatório | Descrição                                      |
|--------------|-------------|------------------------------------------------|
| `--mes`      | Sim         | Mês da competência (1–12)                      |
| `--ano`      | Sim         | Ano da competência (ex.: 2024)                 |
| `--data-dir` | Não         | Diretório de destino dos arquivos (padrão: `data/`) |

**Saída esperada:**

```
============================================================
  RESUMO — Competência 01/2024
============================================================
  Total de servidores  :        1.234.567
  Remuneração média    : R$      5.678,90

  Top 10 maiores remunerações:
  #    Nome                                               Remuneração (R$)
  ---- -------------------------------------------------- ------------------
  1    FULANO DE TAL                                           33.689,09
  ...
============================================================
```

**Arquivos gerados:**

- `data/servidores_MM_AAAA.csv` — tabela de remunerações extraída
- `logs/rpa_AAAAMMDD.log` — log estruturado em JSON de toda a execução

---

## Testes

```bash
pytest
```

---

## Decisões Técnicas

### Por que `requests` em vez de Selenium/Playwright?

O Portal da Transparência disponibiliza arquivos de dados brutos para download direto em URLs públicas e estáveis (seção *Download de Dados*). Usar `requests` para baixar esses arquivos é:

- **Mais confiável**: sem dependência de estado de browser, renderização de JS ou seletores CSS que mudam com redesigns do site.
- **Mais rápido**: download direto vs. navegação interativa.
- **Mais simples de testar**: funções puras que podem ser mockadas sem um browser driver.

Selenium/Playwright só fariam sentido se o download exigisse login, CAPTCHA ou interação com elementos dinâmicos — o que não é o caso deste endpoint público.

### Por que `pandas`?

Os CSVs do portal chegam compactados em ZIP, com encoding `latin-1` e separador `;`. `pandas` resolve em uma linha e oferece `nlargest` para o top-10 com custo O(n) — ideal para arquivos com centenas de milhares de linhas.

### Logging estruturado

Cada execução grava um arquivo `.log` com entradas JSON (timestamp ISO-8601, nível, mensagem, exceção se houver). Isso facilita indexação em ferramentas como ELK ou CloudWatch sem pós-processamento.

---

## Estrutura do projeto

```
.
├── main.py              # Ponto de entrada CLI
├── requirements.txt
├── src/
│   ├── __init__.py
│   ├── downloader.py    # Download do ZIP com retry e backoff
│   ├── processor.py     # Extração do CSV e geração do resumo
│   └── logger_config.py # Logging JSON para arquivo + console
├── tests/
│   ├── __init__.py
│   ├── test_downloader.py
│   └── test_processor.py
├── data/                # Arquivos baixados e CSVs extraídos (gerado em runtime)
└── logs/                # Logs de execução (gerado em runtime)
```

---

## Tratamento de erros

| Situação                              | Comportamento                                          |
|---------------------------------------|--------------------------------------------------------|
| Site fora do ar / timeout             | Retenta até 3×, aguardando 5 s, 10 s e 15 s           |
| Competência não publicada (HTTP 404)  | Falha imediata com mensagem clara (sem retries inúteis)|
| Arquivo já baixado                    | Reutiliza o arquivo local (idempotente)                |
| Coluna de remuneração com nome diferente | Testa lista de alternativas; falha com lista das colunas disponíveis |
| Valores não numéricos no CSV          | São ignorados (NaN), contagem reflete apenas linhas válidas |

---

## Limitações

- O portal publica os dados com alguns dias/semanas de atraso após o fechamento da folha; competências recentes podem retornar 404.
- O download de arquivos mensais pode ultrapassar 500 MB — necessita de boa conexão e espaço em disco.
- O robô não realiza autenticação; caso o portal passe a exigir login para downloads bulk, será necessário adicionar sessão com cookies.
