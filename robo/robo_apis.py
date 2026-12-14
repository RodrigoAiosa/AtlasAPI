"""Robô diário do API Atlas: encontra APIs gratuitas novas para o catálogo.

A cada execução:
1. lê as fontes de robo/fontes.json: listas de APIs e as propostas (pull
   requests) abertas no repositório public-apis, onde APIs novas aparecem todo dia;
2. fica só com as APIs que não pedem chave nem cadastro (Auth = "No");
3. descarta o que o catálogo já tem (mesma regra de duplicata do site);
4. testa o link de cada candidata: só entra a que responder HTTP 200
   (a página abriu; não garante que a API funcione, mas o link do catálogo funciona);
5. grava as aprovadas em dados/apis_robo.json, que o catálogo lê como fonte;
6. acrescenta o registro da execução em dados/robo_log.csv.

Uso:  python robo/robo_apis.py            (limite padrão de 50 APIs novas)
      LIMITE_DIARIO=100 python robo/robo_apis.py
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import re
import sys
import time
import uuid
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import catalog  # noqa: E402

FONTES = RAIZ / "robo" / "fontes.json"
DADOS = RAIZ / "dados" / "apis_robo.json"
LOG = RAIZ / "dados" / "robo_log.csv"
ULTIMA = RAIZ / "dados" / "ultima_atualizacao.json"
HISTORICO = RAIZ / "dados" / "robo_historico.csv"
RECUSADAS = RAIZ / "dados" / "robo_recusadas.json"
CAMPOS_HISTORICO = ["data_hora_brasilia", "execucao", "num_api_anterior", "num_api_atual", "variacao", "adicionadas",
                    "recusadas", "em_espera", "adiadas", "removidas", "total_robo", "fontes_fora_do_ar"]
# Uma API recusada só é testada de novo depois deste prazo; antes disso fica "em espera".
DIAS_PARA_TESTAR_RECUSADA = 7
# Recusas mais antigas que isso saem da memória (a API sumiu das fontes ou já foi retestada).
DIAS_PARA_ESQUECER_RECUSA = 60
LIMITE_DIARIO = int(os.environ.get("LIMITE_DIARIO", "3000"))
TESTES_SIMULTANEOS = 30
# Reconferência das APIs que o robô já adicionou: a cada N dias, e sai do catálogo
# depois de FALHAS_PARA_REMOVER testes seguidos sem HTTP 200 (uma falha só pode ser passageira).
DIAS_ENTRE_RECONFERENCIAS = 7
FALHAS_PARA_REMOVER = 2
CAMPOS_LOG = ["data_hora_brasilia", "execucao", "etapa", "fonte", "nome", "url", "categoria",
              "autenticacao", "status_http", "resultado", "detalhe"]
# Cabeçalhos de navegador comum: muitos sites respondem 403 a quem se identifica como robô.
NAVEGADOR = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/131.0 Safari/537.36",
    "Accept": "text/html,application/json,application/xhtml+xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,pt-BR;q=0.8",
}
# Falhas que costumam ser passageiras: vale tentar de novo antes de recusar.
# Site sem resposta ganha uma tentativa a mais; limite de acessos e erro do servidor, duas.
PASSAGEIRAS = {408, 425, 429, 500, 502, 503, 504, 520, 521, 522, 523, 524}


def ler_tabelas(conteudo: str) -> list[dict]:
    """Lê tabelas | API | Description | Auth | ... com ou sem as colunas HTTPS e CORS."""
    linhas, categoria, i = conteudo.splitlines(), "", 0
    saida = []
    while i < len(linhas):
        linha = linhas[i].strip()
        titulo = re.match(r"^#{2,4}\s+(.+?)\s*#*\s*$", linha)
        if titulo:
            texto = catalog.clean_cell(titulo.group(1))
            categoria = "" if texto.casefold() in catalog.IGNORED_HEADINGS else texto
        colunas = [catalog.clean_cell(c).lower() for c in linha.strip("|").split("|")]
        if not (categoria and len(colunas) >= 3 and colunas[0] == "api" and "description" in colunas and "auth" in colunas):
            i += 1
            continue
        i += 1
        if i < len(linhas) and re.match(r"^\s*\|?\s*:?-{2,}", linhas[i]):
            i += 1
        while i < len(linhas) and linhas[i].strip().startswith("|"):
            celulas = catalog.split_row(linhas[i])
            i += 1
            if len(celulas) < len(colunas):
                continue
            item = dict(zip(colunas, celulas))
            nome, url = catalog.markdown_link(item.get("api", ""))
            if nome and url:
                saida.append({
                    "name": nome, "description": catalog.clean_cell(item.get("description", "")),
                    "auth": catalog.clean_cell(item.get("auth", "")) or "Unknown",
                    "https": catalog.clean_cell(item.get("https", "")) or ("Yes" if url.startswith("https") else "No"),
                    "cors": catalog.clean_cell(item.get("cors", "")) or "Unknown",
                    "url": url, "category": categoria,
                })
    return saida


def _github(caminho: str):
    """Chamada à API do GitHub; no Actions usa o GITHUB_TOKEN para ter limite maior."""
    cabecalhos = {"Accept": "application/vnd.github+json", "User-Agent": "API-Atlas-Robo"}
    if os.environ.get("GITHUB_TOKEN"):
        cabecalhos["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    resposta = requests.get(f"https://api.github.com/{caminho}", headers=cabecalhos, timeout=30)
    resposta.raise_for_status()
    return resposta.json()


def ler_lista(fonte: dict) -> list[tuple[str, dict]]:
    repo, arquivo = fonte["repositorio"], fonte.get("arquivo", "README.md")
    urls = [f"https://raw.githubusercontent.com/{repo}/{ramo}/{arquivo}" for ramo in ("main", "master")]
    return [(fonte["nome"], item) for item in ler_tabelas(catalog.fetch(urls))]


def ler_propostas(fonte: dict) -> list[tuple[str, dict]]:
    """APIs acrescentadas em pull requests abertos (ainda não aceitos na lista oficial).

    Para cada proposta que mexe no README, pega as linhas de tabela acrescentadas e
    procura essas APIs no README da própria proposta, para saber a categoria e a
    autenticação declaradas.
    """
    repo, maximo = fonte["repositorio"], int(fonte.get("max_propostas", 100))
    saida: list[tuple[str, dict]] = []
    propostas = []
    for pagina in range(1, maximo // 100 + 2):
        lote = _github(f"repos/{repo}/pulls?state=open&sort=created&direction=desc&per_page=100&page={pagina}")
        propostas += lote
        if len(lote) < 100 or len(propostas) >= maximo:
            break
    propostas = [pr for pr in propostas[:maximo] if not pr.get("draft") and pr.get("head", {}).get("repo")]

    def arquivos_da(pr):
        try:
            return pr, _github(f"repos/{repo}/pulls/{pr['number']}/files?per_page=30")
        except requests.RequestException:
            return pr, []

    # As propostas são lidas em paralelo (uma chamada à API do GitHub por proposta).
    with ThreadPoolExecutor(max_workers=10) as grupo:
        lidas = list(grupo.map(arquivos_da, propostas))
    for pr, arquivos in lidas:
        for arquivo in arquivos:
            if not arquivo["filename"].lower().endswith("readme.md") or "patch" not in arquivo:
                continue
            novas = {url for linha in arquivo["patch"].splitlines() if linha.startswith("+|")
                     for _, url in [catalog.markdown_link(linha)] if url}
            if not novas:
                continue
            leitura = f"https://raw.githubusercontent.com/{pr['head']['repo']['full_name']}/{pr['head']['sha']}/{arquivo['filename']}"
            try:
                tabela = ler_tabelas(catalog.fetch([leitura]))
            except catalog.CatalogError:
                continue
            for item in tabela:
                if item["url"] in novas:
                    saida.append((f"{repo.split('/')[0]} PR #{pr['number']}", item))
    return saida


# Wikidata: itens com a propriedade "endereço da API" (P6269), sem data de encerramento (P576).
CONSULTA_WIKIDATA = """
SELECT ?item ?itemLabel ?itemDescription ?endpoint WHERE {
  ?item wdt:P6269 ?endpoint .
  FILTER(STRSTARTS(STR(?endpoint), "http"))
  FILTER NOT EXISTS { ?item wdt:P576 [] }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en,pt,es,fr,de". }
}
"""


def ler_wikidata(fonte: dict) -> list[tuple[str, dict]]:
    """APIs cadastradas no Wikidata. A autenticação não é informada lá: fica "Unknown"."""
    resposta = requests.get(
        "https://query.wikidata.org/sparql", params={"query": CONSULTA_WIKIDATA, "format": "json"},
        # A política do Wikidata pede um User-Agent que identifique o robô e um contato.
        headers={"User-Agent": "API-Atlas-Robo/1.0 (https://github.com/RodrigoAiosa/AtlasAPI)",
                 "Accept": "application/sparql-results+json"},
        timeout=120,
    )
    resposta.raise_for_status()
    ignorar = re.compile(fonte.get("ignorar_urls", r"/api\.php$"), re.I)
    saida, vistos = [], set()
    for linha in resposta.json()["results"]["bindings"]:
        url = linha["endpoint"]["value"].strip()
        nome = linha.get("itemLabel", {}).get("value", "").strip()
        item_id = linha["item"]["value"].rsplit("/", 1)[-1]
        # Sem rótulo, o serviço devolve o próprio código (Q123): não serve como nome.
        if not nome or re.fullmatch(r"Q\d+", nome) or ignorar.search(url) or url in vistos:
            continue
        vistos.add(url)
        descricao = linha.get("itemDescription", {}).get("value", "")
        saida.append((f"Wikidata {item_id}", {
            "name": nome, "description": descricao[:300], "auth": "Unknown",
            "https": "Yes" if url.startswith("https") else "No", "cors": "Unknown",
            "url": url, "category": fonte.get("categoria", "Open Data"),
        }))
    return saida


def gratuita_sem_chave(item: dict) -> bool:
    return item["auth"].strip().casefold() in {"no", "none", "não", "nao"}


def testar(url: str) -> tuple[int | None, str]:
    """Status HTTP do link. Falha passageira ganha novas tentativas, com espera."""
    status, detalhe = _uma_tentativa(url)
    if status is None:
        time.sleep(3)
        return _uma_tentativa(url)
    for espera in (5, 20):
        if status not in PASSAGEIRAS:
            break
        time.sleep(espera)
        status, detalhe = _uma_tentativa(url)
    return status, detalhe


def _uma_tentativa(url: str) -> tuple[int | None, str]:
    try:
        resposta = requests.get(url, headers=NAVEGADOR, timeout=10, allow_redirects=True, stream=True)
        resposta.close()
        return resposta.status_code, resposta.url if resposta.url != url else ""
    except requests.RequestException as erro:
        return None, type(erro).__name__


MOTIVOS = {
    401: "pede autenticação", 403: "acesso negado (pode ser bloqueio de robôs)", 404: "página não existe",
    405: "método não aceito", 410: "página removida", 429: "limite de acessos",
}


def reconferir(dados: list[dict], agora: dt.datetime, log) -> int | None:
    """Testa de novo as APIs do robô conferidas há mais de DIAS_ENTRE_RECONFERENCIAS dias.

    Mexe na lista `dados` e devolve quantas saíram, ou None se nenhuma foi testada.
    """
    limite = (agora - dt.timedelta(days=DIAS_ENTRE_RECONFERENCIAS)).date().isoformat()
    vencidas = [api for api in dados if api.get("conferida_em", api.get("adicionada_em", "")) <= limite]
    if not vencidas:
        return None
    with ThreadPoolExecutor(max_workers=TESTES_SIMULTANEOS) as grupo:
        resultados = list(grupo.map(lambda api: testar(api["url"]), vencidas))
    removidas = mantidas = 0
    for api, (status, detalhe) in zip(vencidas, resultados):
        api["conferida_em"] = agora.date().isoformat()
        if status == 200:
            api["falhas_seguidas"] = 0
            mantidas += 1
            continue
        api["falhas_seguidas"] = int(api.get("falhas_seguidas", 0)) + 1
        motivo = detalhe if status is None else MOTIVOS.get(status, "a página não respondeu 200")
        if api["falhas_seguidas"] >= FALHAS_PARA_REMOVER:
            dados.remove(api)
            removidas += 1
            log("reconferencia", "removida", api.get("fonte_original", ""), api, status or "",
                f"{FALHAS_PARA_REMOVER} testes seguidos sem 200: {motivo}")
        else:
            log("reconferencia", "falhou_uma_vez", api.get("fonte_original", ""), api, status or "",
                f"{motivo}; sai do catálogo se falhar de novo na próxima reconferência")
    if mantidas:
        log("reconferencia", "mantidas", "várias", status=200, detalhe=f"{mantidas} APIs continuam respondendo 200")
    return removidas


def ler_recusas(agora: dt.datetime) -> dict[str, dict]:
    """Recusas guardadas, sem as antigas demais para importar."""
    try:
        recusas = json.loads(RECUSADAS.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}
    esquecer = (agora - dt.timedelta(days=DIAS_PARA_ESQUECER_RECUSA)).date().isoformat()
    return {chave: r for chave, r in recusas.items() if r.get("recusada_em", "") > esquecer}


def gravar_recusas(recusas: dict[str, dict]) -> None:
    RECUSADAS.parent.mkdir(exist_ok=True)
    ordenadas = dict(sorted(recusas.items(), key=lambda par: (par[1].get("recusada_em", ""), par[0]), reverse=True))
    RECUSADAS.write_text(json.dumps(ordenadas, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def anexar_csv(caminho: Path, campos: list[str], linhas: list[dict]) -> None:
    """Acrescenta linhas; se o arquivo tem colunas antigas, reescreve com as novas (as que faltam ficam vazias)."""
    caminho.parent.mkdir(exist_ok=True)
    if caminho.exists():
        with caminho.open(newline="", encoding="utf-8") as arquivo:
            leitor = csv.DictReader(arquivo)
            if leitor.fieldnames and leitor.fieldnames != campos:
                antigas = list(leitor)
                with caminho.open("w", newline="", encoding="utf-8") as saida:
                    escritor = csv.DictWriter(saida, fieldnames=campos, extrasaction="ignore")
                    escritor.writeheader()
                    escritor.writerows(antigas)
    novo = not caminho.exists() or caminho.stat().st_size == 0
    with caminho.open("a", newline="", encoding="utf-8") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos)
        if novo:
            escritor.writeheader()
        escritor.writerows(linhas)


def ler_dados() -> list[dict]:
    try:
        return json.loads(DADOS.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return []


def main() -> int:
    agora = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    # Os CSVs mostram o horário de Brasília; o arquivo lido pelo site continua em UTC.
    brasilia = agora.astimezone(ZoneInfo("America/Sao_Paulo"))
    data_hora_brasilia = brasilia.strftime("%Y-%m-%d %H:%M:%S")
    execucao = brasilia.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    registro: list[dict] = []

    def log(etapa, resultado, fonte="", item=None, status="", detalhe=""):
        item = item or {}
        registro.append({
            "data_hora_brasilia": data_hora_brasilia, "execucao": execucao, "etapa": etapa, "fonte": fonte,
            "nome": item.get("name", ""), "url": item.get("url", ""), "categoria": item.get("category", ""),
            "autenticacao": item.get("auth", ""), "status_http": status, "resultado": resultado, "detalhe": detalhe,
        })

    # Catálogo atual, já com o que o robô adicionou antes (dados/apis_robo.json entra como fonte).
    # O mesmo carregador do site, que lê as fontes do catálogo em paralelo.
    import web_api
    atuais, falhas = web_api.carregar_catalogo()
    log("inicio", "catalogo_carregado", detalhe=f"{len(atuais)} APIs no catálogo; fontes fora do ar: {', '.join(falhas) or 'nenhuma'}")

    candidatas: list[tuple[str, dict]] = []
    for fonte in json.loads(FONTES.read_text(encoding="utf-8"))["fontes"]:
        leitor = {"propostas": ler_propostas, "wikidata": ler_wikidata}.get(fonte.get("tipo"), ler_lista)
        try:
            itens = leitor(fonte)
        except (catalog.CatalogError, requests.RequestException, ValueError, KeyError) as erro:
            detalhe = getattr(erro, "detail", "") or f"{type(erro).__name__}: {erro}"
            log("fonte", "fonte_indisponivel", fonte["nome"], detalhe=detalhe[:200])
            continue
        # Fontes que não informam a autenticação (Wikidata) entram pelo teste do link.
        aceita_sem_info = bool(fonte.get("aceita_autenticacao_nao_informada"))
        livres = [(origem, i) for origem, i in itens
                  if gratuita_sem_chave(i) or (aceita_sem_info and i["auth"] == "Unknown")]
        # merge() devolve o catálogo mais o que for novo; o que vem depois de `atuais` é novidade.
        origem_por_url = {catalog._url_key(i["url"]): origem for origem, i in livres}
        novas = catalog.merge(atuais + [c for _, c in candidatas], [(fonte["nome"], [i for _, i in livres], True)])
        novas = novas[len(atuais) + len(candidatas):]
        log("fonte", "lida", fonte["nome"],
            detalhe=f"{len(itens)} APIs na fonte; {len(livres)} sem chave" + (" ou sem autenticação informada" if aceita_sem_info else "") + f"; {len(novas)} ainda fora do catálogo")
        candidatas += [(origem_por_url.get(catalog._url_key(n["url"]), fonte["nome"]),
                        {k: n[k] for k in catalog.COLUMNS if k != "source"}) for n in novas]

    # Recusadas há menos de DIAS_PARA_TESTAR_RECUSADA dias esperam: testar todo dia a mesma
    # página quebrada só gasta tempo e enche o log.
    recusas = ler_recusas(agora)
    limite_recusa = (agora - dt.timedelta(days=DIAS_PARA_TESTAR_RECUSADA)).date().isoformat()
    em_espera = [c for c in candidatas if recusas.get(catalog._url_key(c[1]["url"]), {}).get("recusada_em", "") > limite_recusa]
    if em_espera:
        candidatas = [c for c in candidatas if recusas.get(catalog._url_key(c[1]["url"]), {}).get("recusada_em", "") <= limite_recusa]
        log("candidata", "em_espera", "várias",
            detalhe=f"{len(em_espera)} APIs recusadas há menos de {DIAS_PARA_TESTAR_RECUSADA} dias; voltam a ser testadas depois desse prazo")

    para_testar = candidatas[:LIMITE_DIARIO]
    adiadas = candidatas[LIMITE_DIARIO:]
    if len(adiadas) <= 50:
        for fonte, item in adiadas:
            log("candidata", "adiada_limite_diario", fonte, item, detalhe=f"limite de {LIMITE_DIARIO} por dia; volta na próxima execução")
    else:
        # Muitas adiadas (Wikidata): uma linha de resumo em vez de milhares.
        log("candidata", "adiada_limite_diario", "várias",
            detalhe=f"{len(adiadas)} APIs passaram do limite de {LIMITE_DIARIO} por dia; voltam nas próximas execuções")

    with ThreadPoolExecutor(max_workers=TESTES_SIMULTANEOS) as grupo:
        resultados = list(grupo.map(lambda par: testar(par[1]["url"]), para_testar))

    dados = ler_dados()
    removidas = reconferir(dados, agora, log)
    adicionadas = 0
    motivos_recusa: dict[str, int] = {}
    for (fonte, item), (status, detalhe) in zip(para_testar, resultados):
        chave = catalog._url_key(item["url"])
        if status != 200:
            # Fica guardada para não ser testada de novo antes do prazo; o log recebe só o resumo.
            anterior_recusa = recusas.get(chave, {})
            recusas[chave] = {"url": item["url"], "nome": item["name"], "fonte": fonte, "status_http": status or "",
                              "motivo": detalhe if status is None else MOTIVOS.get(status, "a página não respondeu 200"),
                              "recusada_em": agora.date().isoformat(), "vezes": int(anterior_recusa.get("vezes", 0)) + 1}
            resultado = "recusada_sem_resposta" if status is None else f"recusada_status_{status}"
            motivos_recusa[resultado] = motivos_recusa.get(resultado, 0) + 1
            continue
        recusas.pop(chave, None)
        dados.append({**item, "fonte_original": fonte, "adicionada_em": agora.date().isoformat(),
                      "conferida_em": agora.date().isoformat(), "falhas_seguidas": 0})
        adicionadas += 1
        log("candidata", "adicionada", fonte, item, status, f"redireciona para {detalhe}"[:200] if detalhe else "")
    for resultado, quantas in sorted(motivos_recusa.items(), key=lambda par: -par[1]):
        status = resultado.rsplit("_", 1)[-1] if resultado.startswith("recusada_status_") else ""
        motivo = MOTIVOS.get(int(status), "a página não respondeu 200") if status else "o site não respondeu"
        log("candidata", resultado, "várias", status=status,
            detalhe=f"{quantas} APIs ({motivo}); lista completa em dados/robo_recusadas.json")
    gravar_recusas(recusas)

    if adicionadas or removidas is not None:
        DADOS.parent.mkdir(exist_ok=True)
        DADOS.write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    log("fim", "concluida", detalhe=f"{adicionadas} APIs adicionadas (HTTP 200); {len(para_testar) - adicionadas} recusadas; {len(em_espera)} em espera; "
                                     f"{max(len(candidatas) - LIMITE_DIARIO, 0)} adiadas; {removidas or 0} removidas na reconferência; "
                                     f"total do robô: {len(dados)}")

    anexar_csv(LOG, CAMPOS_LOG, registro)

    # Histórico: uma linha por execução, com o tamanho do catálogo antes e depois.
    anterior = len(atuais)
    atual = anterior + adicionadas - (removidas or 0)
    anexar_csv(HISTORICO, CAMPOS_HISTORICO, [{
        "data_hora_brasilia": data_hora_brasilia, "execucao": execucao, "num_api_anterior": anterior,
        "num_api_atual": atual, "variacao": atual - anterior, "adicionadas": adicionadas,
        "recusadas": len(para_testar) - adicionadas, "em_espera": len(em_espera),
        "adiadas": max(len(candidatas) - LIMITE_DIARIO, 0),
        "removidas": removidas or 0, "total_robo": len(dados), "fontes_fora_do_ar": "; ".join(falhas),
    }])

    # Data e hora da execução, mostradas no topo do site.
    ULTIMA.write_text(json.dumps({
        "data_hora_utc": agora.isoformat(), "adicionadas": adicionadas, "removidas": removidas or 0,
        "total_robo": len(dados),
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(registro[-1]["detalhe"])
    saida = os.environ.get("GITHUB_OUTPUT")
    if saida:
        with open(saida, "a", encoding="utf-8") as arquivo:
            arquivo.write(f"adicionadas={adicionadas}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
