"""Projeto Python: junta vários kits em um projeto Python completo, pronto para rodar.

O projeto sai com um módulo por kit em `coletores/` (cada um com a função
`coletar()`, que devolve um DataFrame), um `main.py` que roda todos e salva
os dados em CSV ou Excel, testes, README, requirements e o restante dos
arquivos de um projeto Python.
"""
from __future__ import annotations

import io
import datetime
import json
import re
import zipfile

import kits
from i18n import lang

PROJETO = "AtlasPython"

# Módulos importados pelos kits que não fazem parte da biblioteca padrão.
PACOTES = {"pandas": "pandas>=2.0", "requests": "requests>=2.31"}
EXTRAS = ["openpyxl>=3.1"]  # para salvar em Excel

TEXTOS = {
    "pt": {
        "doc_modulo": "{titulo}.\n\nFonte: {fonte}\nDocumentação: {docs}\nTabela: {tabela}",
        "doc_funcao": "Baixa os dados da API e devolve um DataFrame com as colunas: {colunas}.",
        "readme_intro": "Projeto Python gerado pelo [API Atlas]({site}) em {data}. Ele baixa dados de APIs públicas e gratuitas e salva cada tabela em CSV ou Excel, pronta para análise em pandas, no Excel ou no Power BI.",
        "readme_tabelas": "Tabelas",
        "readme_col_tabela": "Tabela", "readme_col_kit": "Dados", "readme_col_fonte": "Fonte",
        "readme_col_arquivo": "Arquivo", "readme_col_params": "Parâmetros",
        "readme_sem_params": "—",
        "readme_rodar": "Como rodar",
        "readme_rodar_passos": [
            "Instale o Python 3.10 ou mais novo.",
            "Crie um ambiente virtual e instale as dependências:",
        ],
        "readme_depois": "Rode a coleta. Os arquivos ficam na pasta `dados/`:",
        "readme_opcoes": "Opções",
        "readme_op_tabelas": "só as tabelas indicadas",
        "readme_op_formato": "formato de saída: `csv` (padrão), `excel` (um arquivo com uma aba por tabela) ou os dois",
        "readme_op_saida": "outra pasta de saída",
        "readme_op_lista": "mostra as tabelas disponíveis e sai",
        "readme_estrutura": "Estrutura",
        "readme_est": {
            "main.py": "roda a coleta e salva os arquivos",
            "config.py": "pasta de saída e formato do CSV",
            "coletores/": "um módulo por tabela, cada um com a função `coletar()`",
            "tests/": "testes com pytest",
            "dados/": "arquivos gerados (fora do Git)",
        },
        "readme_params_titulo": "Parâmetros",
        "readme_params": "Os valores escolhidos no site (período, cidade, moeda…) estão no início da função `coletar()` de cada arquivo em `coletores/`. Troque ali e rode de novo.",
        "readme_codigo": "Usar no seu código",
        "readme_testes": "Testes",
        "readme_testes_txt": "Os testes de estrutura rodam sem internet. Os de integração chamam as APIs de verdade:",
        "readme_powerbi": "No Power BI",
        "readme_powerbi_txt": "Use **Obter dados → Texto/CSV** nos arquivos de `dados/`, ou **Obter dados → Script Python** com o conteúdo de um módulo de `coletores/` seguido de `df = coletar()`.",
        "readme_fonte": "Os dados pertencem às suas fontes. Confira os termos de uso de cada API antes de redistribuir.",
        "main_doc": "{titulo}: baixa os dados das APIs e salva cada tabela em `dados/`.\n\nUso:\n    python main.py\n    python main.py --tabelas {exemplo}\n    python main.py --formato csv excel",
        "arg_desc": "Baixa os dados das APIs públicas e salva cada tabela em arquivo.",
        "arg_tabelas": "tabelas a coletar (padrão: todas)",
        "arg_formato": "formato de saída (padrão: csv)",
        "arg_saida": "pasta de saída (padrão: {padrao})",
        "arg_listar": "lista as tabelas disponíveis e sai",
        "log_coletando": "Coletando %s...",
        "log_ok": "%s: %d linhas salvas em %.1f s",
        "log_vazia": "%s: a API não devolveu linhas",
        "log_erro": "%s: falhou (%s)",
        "log_excel": "Excel salvo em %s",
        "log_fim": "Pronto: %d de %d tabelas coletadas. Arquivos em %s",
        "config_doc": "Configurações do projeto.",
        "config_pasta": "Pasta onde os arquivos são salvos.",
        "config_csv": "Formato do CSV: ponto e vírgula e vírgula decimal abrem direto no Excel em português.",
        "config_excel": "Nome do arquivo Excel (uma aba por tabela).",
        "init_doc": "Coletores: cada tabela tem uma função que devolve um DataFrame.",
        "test_doc": "Testes do projeto. Os marcados como integracao chamam as APIs e precisam de internet.",
        "test_registro": "Todas as tabelas estão registradas e têm uma função coletar.",
        "test_integracao": "Cada coletor devolve um DataFrame com as colunas esperadas.",
        "marker": "integracao: chama as APIs de verdade (precisa de internet)",
        "descricao": "Coleta de dados de APIs públicas gerada pelo API Atlas",
    },
    "en": {
        "doc_modulo": "{titulo}.\n\nSource: {fonte}\nDocumentation: {docs}\nTable: {tabela}",
        "doc_funcao": "Downloads the data from the API and returns a DataFrame with the columns: {colunas}.",
        "readme_intro": "Python project generated by [API Atlas]({site}) on {data}. It downloads data from free public APIs and saves each table as CSV or Excel, ready for analysis in pandas, Excel or Power BI.",
        "readme_tabelas": "Tables",
        "readme_col_tabela": "Table", "readme_col_kit": "Data", "readme_col_fonte": "Source",
        "readme_col_arquivo": "File", "readme_col_params": "Parameters",
        "readme_sem_params": "—",
        "readme_rodar": "How to run",
        "readme_rodar_passos": [
            "Install Python 3.10 or newer.",
            "Create a virtual environment and install the dependencies:",
        ],
        "readme_depois": "Run the collection. The files go to the `dados/` folder:",
        "readme_opcoes": "Options",
        "readme_op_tabelas": "only the given tables",
        "readme_op_formato": "output format: `csv` (default), `excel` (one file with a sheet per table) or both",
        "readme_op_saida": "another output folder",
        "readme_op_lista": "lists the available tables and exits",
        "readme_estrutura": "Structure",
        "readme_est": {
            "main.py": "runs the collection and saves the files",
            "config.py": "output folder and CSV format",
            "coletores/": "one module per table, each with a `coletar()` function",
            "tests/": "pytest tests",
            "dados/": "generated files (kept out of Git)",
        },
        "readme_params_titulo": "Parameters",
        "readme_params": "The values chosen on the site (period, city, currency…) are at the start of the `coletar()` function in each file under `coletores/`. Change them there and run again.",
        "readme_codigo": "Use it in your code",
        "readme_testes": "Tests",
        "readme_testes_txt": "The structure tests run offline. The integration tests call the real APIs:",
        "readme_powerbi": "In Power BI",
        "readme_powerbi_txt": "Use **Get data → Text/CSV** on the files in `dados/`, or **Get data → Python script** with the contents of a module from `coletores/` followed by `df = coletar()`.",
        "readme_fonte": "The data belongs to its sources. Check each API's terms of use before redistributing it.",
        "main_doc": "{titulo}: downloads the data from the APIs and saves each table in `dados/`.\n\nUsage:\n    python main.py\n    python main.py --tabelas {exemplo}\n    python main.py --formato csv excel",
        "arg_desc": "Downloads data from public APIs and saves each table to a file.",
        "arg_tabelas": "tables to collect (default: all)",
        "arg_formato": "output format (default: csv)",
        "arg_saida": "output folder (default: {padrao})",
        "arg_listar": "lists the available tables and exits",
        "log_coletando": "Collecting %s...",
        "log_ok": "%s: %d rows saved in %.1f s",
        "log_vazia": "%s: the API returned no rows",
        "log_erro": "%s: failed (%s)",
        "log_excel": "Excel saved to %s",
        "log_fim": "Done: %d of %d tables collected. Files in %s",
        "config_doc": "Project settings.",
        "config_pasta": "Folder where the files are saved.",
        "config_csv": "CSV format.",
        "config_excel": "Excel file name (one sheet per table).",
        "init_doc": "Collectors: each table has a function that returns a DataFrame.",
        "test_doc": "Project tests. The ones marked integracao call the APIs and need internet access.",
        "test_registro": "Every table is registered and has a coletar function.",
        "test_integracao": "Each collector returns a DataFrame with the expected columns.",
        "marker": "integracao: calls the real APIs (needs internet access)",
        "descricao": "Public API data collection generated by API Atlas",
    },
}
SITE = "https://atlasapi-delta.vercel.app/"


def _tx(chave: str, **valores):
    texto = TEXTOS.get(lang(), TEXTOS["pt"])[chave]
    return texto.format(**valores) if valores and isinstance(texto, str) else texto


def _nome_modulo(kit: dict) -> str:
    return re.sub(r"\W+", "_", kit["id"]).strip("_").lower()


def _separar(codigo: str) -> tuple[list[str], list[str]]:
    """(imports do início, resto do código). Os imports ficam no topo do módulo."""
    linhas = codigo.strip("\n").splitlines()
    imports, i = [], 0
    while i < len(linhas) and (not linhas[i].strip() or re.match(r"^(import|from)\s", linhas[i])):
        if linhas[i].strip():
            imports.append(linhas[i])
        i += 1
    return imports, linhas[i:]


def _colunas(kit: dict) -> list[str]:
    return [c.strip() for c in (kits.tr(kit, "colunas") or "").split(",") if c.strip()]


def modulo(kit: dict, valores: dict) -> str:
    """Código do módulo de um kit: imports no topo e o script dentro de `coletar()`."""
    imports, corpo = _separar(kits.preencher(kit["python"], valores))
    padrao = ["import pandas as pd"] if not any("pandas" in linha for linha in imports) else []
    doc = _tx("doc_modulo", titulo=kits.tr(kit, "titulo"), fonte=kits.tr(kit, "fonte"),
              docs=kit["docs"], tabela=kit["tabela"])
    colunas = ", ".join(_colunas(kit)) or "-"
    linhas = ['"""' + doc + '\n"""', "from __future__ import annotations", ""]
    linhas += sorted(set(imports + padrao), key=lambda x: (x.startswith("from"), x))
    linhas += ["", "", "def coletar() -> pd.DataFrame:", f'    """{_tx("doc_funcao", colunas=colunas)}"""']
    while corpo and not corpo[-1].strip():
        corpo.pop()
    linhas += [("    " + linha) if linha.strip() else "" for linha in corpo]
    linhas += ["    return df", "", "", 'if __name__ == "__main__":', "    print(coletar().head())", ""]
    return "\n".join(linhas)


def planejar(selecao: list[tuple[dict, dict]]) -> list[dict]:
    """Um item por kit escolhido (sem repetir), com o nome do módulo e o código."""
    itens, vistos = [], set()
    for kit, valores in selecao:
        if kit["id"] in vistos:
            continue
        vistos.add(kit["id"])
        itens.append({"kit": kit, "valores": valores, "modulo": _nome_modulo(kit), "tabela": kit["tabela"],
                      "codigo": modulo(kit, valores)})
    return itens


def _requisitos(itens: list[dict]) -> list[str]:
    usados = set()
    for item in itens:
        for linha in _separar(item["codigo"])[0]:
            raiz = re.match(r"^(?:from|import)\s+([\w]+)", linha)
            if raiz and raiz.group(1) in PACOTES:
                usados.add(raiz.group(1))
    usados |= {"pandas", "requests"}
    return sorted(PACOTES[p] for p in usados) + EXTRAS


def _params_texto(item: dict) -> str:
    kit, partes = item["kit"], []
    for parametro in kit["parametros"]:
        rotulo = kits.tr_parametro(kit, parametro, "rotulo")
        valor = item["valores"].get(parametro["chave"], "")
        partes.append(f"{rotulo}: `{valor}`")
    return "; ".join(partes) or _tx("readme_sem_params")


def _readme(itens: list[dict], titulo: str) -> str:
    hoje = datetime.date.today()
    data = hoje.strftime("%d/%m/%Y") if lang() == "pt" else hoje.isoformat()
    linhas = [f"# {titulo}", "", _tx("readme_intro", site=SITE, data=data), "", f"## {_tx('readme_tabelas')}", "",
              f"| {_tx('readme_col_tabela')} | {_tx('readme_col_kit')} | {_tx('readme_col_fonte')} | "
              f"{_tx('readme_col_arquivo')} | {_tx('readme_col_params')} |",
              "|---|---|---|---|---|"]
    for item in itens:
        kit = item["kit"]
        linhas.append(f"| `{item['tabela']}` | {kits.tr(kit, 'titulo')} | [{kits.tr(kit, 'fonte')}]({kit['docs']}) | "
                      f"`coletores/{item['modulo']}.py` | {_params_texto(item)} |")
    exemplo = itens[0]["tabela"]
    linhas += ["", f"## {_tx('readme_rodar')}", "", "1. " + _tx("readme_rodar_passos")[0],
               "2. " + _tx("readme_rodar_passos")[1], "", "```bash", "python -m venv .venv",
               "# Windows: .venv\\Scripts\\activate", "# macOS/Linux: source .venv/bin/activate",
               "pip install -r requirements.txt", "```", "", "3. " + _tx("readme_depois"), "", "```bash",
               "python main.py", "```", "", f"### {_tx('readme_opcoes')}", "", "```bash",
               f"python main.py --tabelas {exemplo}   # {_tx('readme_op_tabelas')}",
               f"python main.py --formato csv excel   # {_tx('readme_op_formato')}",
               f"python main.py --saida minha_pasta   # {_tx('readme_op_saida')}",
               f"python main.py --listar              # {_tx('readme_op_lista')}", "```", "",
               f"## {_tx('readme_params_titulo')}", "", _tx("readme_params"), "",
               f"## {_tx('readme_codigo')}", "", "```python",
               f"from coletores.{itens[0]['modulo']} import coletar", "", "df = coletar()", "print(df.head())",
               "```", "", f"## {_tx('readme_estrutura')}", "", "```"]
    arvore = [f"{PROJETO}/", "├── README.md", "├── requirements.txt", "├── requirements-dev.txt",
              "├── pyproject.toml", "├── .gitignore", "├── config.py", "├── main.py", "├── coletores/",
              "│   ├── __init__.py"]
    arvore += [f"│   ├── {i['modulo']}.py" for i in itens[:-1]] + [f"│   └── {itens[-1]['modulo']}.py"]
    arvore += ["├── tests/", "│   └── test_coletores.py", "└── dados/"]
    linhas += arvore + ["```", ""]
    linhas += [f"- `{nome}`: {texto}" for nome, texto in _tx("readme_est").items()]
    linhas += ["", f"## {_tx('readme_testes')}", "", _tx("readme_testes_txt"), "", "```bash",
               "pip install -r requirements-dev.txt", "pytest                 # " + ("sem internet" if lang() == "pt" else "offline"),
               "pytest -m integracao   # " + ("chama as APIs" if lang() == "pt" else "calls the APIs"), "```", "",
               f"## {_tx('readme_powerbi')}", "", _tx("readme_powerbi_txt"), "", "---", "", _tx("readme_fonte"), ""]
    return "\n".join(linhas)


def _main(itens: list[dict], titulo: str) -> str:
    doc = _tx("main_doc", titulo=titulo, exemplo=itens[0]["tabela"])
    return f'''"""{doc}
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

import pandas as pd

import config
from coletores import COLETORES

log = logging.getLogger("{PROJETO.lower()}")


def sem_fuso(df: pd.DataFrame) -> pd.DataFrame:
    """O Excel não aceita datas com fuso horário: remove o fuso das colunas de data."""
    df = df.copy()
    for coluna in df.columns:
        if isinstance(df[coluna].dtype, pd.DatetimeTZDtype):
            df[coluna] = df[coluna].dt.tz_localize(None)
    return df


def salvar_csv(nome: str, df: pd.DataFrame, pasta: Path) -> Path:
    caminho = pasta / f"{{nome}}.csv"
    df.to_csv(caminho, index=False, sep=config.CSV_SEPARADOR, decimal=config.CSV_DECIMAL, encoding="utf-8-sig")
    return caminho


def salvar_excel(tabelas: dict[str, pd.DataFrame], pasta: Path) -> Path:
    caminho = pasta / config.ARQUIVO_EXCEL
    with pd.ExcelWriter(caminho) as arquivo:
        for nome, df in tabelas.items():
            sem_fuso(df).to_excel(arquivo, sheet_name=nome[:31], index=False)
    return caminho


def argumentos(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description={json.dumps(_tx("arg_desc"), ensure_ascii=False)})
    parser.add_argument("--tabelas", nargs="+", choices=sorted(COLETORES), metavar="TABELA",
                        help={json.dumps(_tx("arg_tabelas"), ensure_ascii=False)})
    parser.add_argument("--formato", nargs="+", choices=["csv", "excel"], default=["csv"],
                        help={json.dumps(_tx("arg_formato"), ensure_ascii=False)})
    parser.add_argument("--saida", type=Path, default=config.PASTA_DADOS,
                        help={json.dumps(_tx("arg_saida", padrao="dados/"), ensure_ascii=False)})
    parser.add_argument("--listar", action="store_true", help={json.dumps(_tx("arg_listar"), ensure_ascii=False)})
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-7s  %(message)s", datefmt="%H:%M:%S")
    args = argumentos(argv)
    if args.listar:
        for nome in sorted(COLETORES):
            print(nome)
        return 0
    nomes = args.tabelas or list(COLETORES)
    args.saida.mkdir(parents=True, exist_ok=True)
    coletadas: dict[str, pd.DataFrame] = {{}}
    for nome in nomes:
        log.info({json.dumps(_tx("log_coletando"), ensure_ascii=False)}, nome)
        inicio = time.perf_counter()
        try:
            df = COLETORES[nome]()
        except Exception as erro:  # uma API fora do ar não interrompe as outras
            log.error({json.dumps(_tx("log_erro"), ensure_ascii=False)}, nome, erro)
            continue
        if df.empty:
            log.warning({json.dumps(_tx("log_vazia"), ensure_ascii=False)}, nome)
        if "csv" in args.formato:
            salvar_csv(nome, df, args.saida)
        coletadas[nome] = df
        log.info({json.dumps(_tx("log_ok"), ensure_ascii=False)}, nome, len(df), time.perf_counter() - inicio)
    if "excel" in args.formato and coletadas:
        log.info({json.dumps(_tx("log_excel"), ensure_ascii=False)}, salvar_excel(coletadas, args.saida))
    log.info({json.dumps(_tx("log_fim"), ensure_ascii=False)}, len(coletadas), len(nomes), args.saida.resolve())
    return 0 if len(coletadas) == len(nomes) else 1


if __name__ == "__main__":
    sys.exit(main())
'''


def _config() -> str:
    separador, decimal = (";", ",") if lang() == "pt" else (",", ".")
    return f'''"""{_tx("config_doc")}"""
from pathlib import Path

# {_tx("config_pasta")}
PASTA_DADOS = Path(__file__).parent / "dados"

# {_tx("config_csv")}
CSV_SEPARADOR = "{separador}"
CSV_DECIMAL = "{decimal}"

# {_tx("config_excel")}
ARQUIVO_EXCEL = "{PROJETO.lower()}.xlsx"
'''


def _init(itens: list[dict]) -> str:
    linhas = [f'"""{_tx("init_doc")}"""']
    linhas += [f"from . import {i['modulo']}" for i in itens]
    linhas += ["", "# Nome da tabela -> função que devolve o DataFrame." if lang() == "pt"
               else "# Table name -> function that returns the DataFrame.", "COLETORES = {"]
    linhas += [f'    "{i["tabela"]}": {i["modulo"]}.coletar,' for i in itens]
    linhas += ["}", ""]
    return "\n".join(linhas)


def _testes(itens: list[dict]) -> str:
    esperadas = {i["tabela"]: _colunas(i["kit"]) for i in itens}
    return f'''"""{_tx("test_doc")}"""
import pandas as pd
import pytest

from coletores import COLETORES

COLUNAS = {json.dumps(esperadas, ensure_ascii=False, indent=4)}


def test_registro():
    """{_tx("test_registro")}"""
    assert set(COLETORES) == set(COLUNAS)
    assert all(callable(funcao) for funcao in COLETORES.values())


@pytest.mark.integracao
@pytest.mark.parametrize("nome", sorted(COLETORES))
def test_coleta(nome):
    """{_tx("test_integracao")}"""
    df = COLETORES[nome]()
    assert isinstance(df, pd.DataFrame)
    faltando = [c for c in COLUNAS[nome] if c not in df.columns]
    assert not faltando, faltando
'''


def _pyproject(titulo: str, requisitos: list[str]) -> str:
    deps = ",\n".join(f'    "{r}"' for r in requisitos)
    return f'''[project]
name = "{PROJETO.lower()}"
version = "0.1.0"
description = {json.dumps(f"{titulo}: {_tx('descricao')}", ensure_ascii=False)}
readme = "README.md"
requires-python = ">=3.10"
dependencies = [
{deps},
]

[tool.pytest.ini_options]
addopts = "-m 'not integracao'"
markers = [
    {json.dumps(_tx("marker"), ensure_ascii=False)},
]
'''


GITIGNORE = """# Python
__pycache__/
*.py[cod]
.pytest_cache/

# Ambientes virtuais
.venv/
venv/
env/

# Dados gerados
dados/*
!dados/.gitkeep

# Editores e sistema
.vscode/
.idea/
.DS_Store
Thumbs.db
"""


def arquivos(itens: list[dict], titulo: str) -> dict[str, str]:
    """Arquivos do projeto: caminho dentro do .zip -> conteúdo."""
    requisitos = _requisitos(itens)
    raiz = f"{PROJETO}/"
    saida = {
        "README.md": _readme(itens, titulo),
        "requirements.txt": "\n".join(requisitos) + "\n",
        "requirements-dev.txt": "-r requirements.txt\npytest>=8.0\n",
        "pyproject.toml": _pyproject(titulo, requisitos),
        ".gitignore": GITIGNORE,
        "config.py": _config(),
        "main.py": _main(itens, titulo),
        "coletores/__init__.py": _init(itens),
        "tests/__init__.py": "",
        "tests/conftest.py": "import sys\nfrom pathlib import Path\n\nsys.path.insert(0, str(Path(__file__).parent.parent))\n",
        "tests/test_coletores.py": _testes(itens),
        "dados/.gitkeep": "",
    }
    for item in itens:
        saida[f"coletores/{item['modulo']}.py"] = item["codigo"]
    return {raiz + caminho: conteudo for caminho, conteudo in saida.items()}


def compactar(conteudo: dict[str, str]) -> bytes:
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as pacote:
        for caminho, texto in conteudo.items():
            pacote.writestr(caminho, texto.encode("utf-8"))
    return memoria.getvalue()


def resumo(itens: list[dict], titulo: str) -> dict:
    """O que o site mostra antes do download: tabelas e arquivos do projeto."""
    conteudo = arquivos(itens, titulo)
    return {
        "tabelas": [{"nome": i["tabela"], "modulo": f"coletores/{i['modulo']}.py",
                     "titulo": kits.tr(i["kit"], "titulo"), "colunas": len(_colunas(i["kit"]))} for i in itens],
        "arquivos": [caminho.split("/", 1)[1] for caminho in conteudo],
        "requisitos": _requisitos(itens),
    }
