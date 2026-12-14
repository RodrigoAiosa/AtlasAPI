"""Teste semanal de todas as APIs do catálogo: está no ar ou não?

Abre o link de cada API do catálogo (as das listas originais e as do robô diário),
com o mesmo teste de navegador do robô, e grava o resultado em dados/saude_apis.json.
O site usa esse arquivo para mostrar o selo "Online" ou "Fora do ar" e para
esconder as quebradas, se o visitante quiser.

Estados:
- online: o link respondeu 2xx (depois de seguir os redirecionamentos);
- fora: o link não existe mais (404, 410), o site não responde ou dá erro de servidor,
  mesmo depois das novas tentativas e de um segundo teste no fim da execução.
  "f" conta os testes semanais seguidos em que ficou fora; com SEMANAS_PARA_SAIR,
  a API deixa de aparecer no site (volta sozinha se o link voltar a responder);
- incerto: o site respondeu, mas recusou o teste (401, 403, 405, 429 e outros 4xx).
  Muitos sites bloqueiam robôs; isso não quer dizer que a API esteja fora do ar,
  então essas ficam sem selo.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "robo"))
import catalog  # noqa: E402
from robo_apis import anexar_csv, testar  # noqa: E402

SAUDE = RAIZ / "dados" / "saude_apis.json"
HISTORICO = RAIZ / "dados" / "saude_historico.csv"
CAMPOS_HISTORICO = ["data_hora_brasilia", "testadas", "online", "fora", "incerto", "minutos", "fontes_fora_do_ar"]
TESTES_SIMULTANEOS = 50
# Quem falhou no primeiro teste ganha um segundo, alguns minutos depois, antes de ser marcado "fora".
ESPERA_SEGUNDO_TESTE = 60
# Testes semanais seguidos fora do ar para a API sair do site.
SEMANAS_PARA_SAIR = 2


def estado(status: int | None) -> str:
    if status is not None and 200 <= status < 300:
        return "online"
    if status is None or status in (404, 410) or status >= 500:
        return "fora"
    return "incerto"


def testar_todas(urls: list[str]) -> dict[str, tuple[int | None, str]]:
    with ThreadPoolExecutor(max_workers=TESTES_SIMULTANEOS) as grupo:
        return dict(zip(urls, grupo.map(testar, urls)))


def main() -> int:
    inicio = time.time()
    agora = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    import web_api
    apis, falhas = web_api.carregar_catalogo()

    # Uma URL por chave (o catálogo já não repete links, mas a chave ignora barra final e afins).
    urls = {}
    for api in apis:
        if api.get("url"):
            urls.setdefault(catalog._url_key(api["url"]), api["url"])

    resultados = testar_todas(list(urls.values()))
    falharam = [u for u, (status, _) in resultados.items() if estado(status) == "fora"]
    if falharam:
        time.sleep(ESPERA_SEGUNDO_TESTE)
        resultados.update(testar_todas(falharam))

    anteriores = {}
    try:
        anteriores = json.loads(SAUDE.read_text(encoding="utf-8")).get("apis", {})
    except (FileNotFoundError, ValueError):
        pass

    saida, contagem = {}, {"online": 0, "fora": 0, "incerto": 0}
    for chave, url in urls.items():
        status, _ = resultados[url]
        e = estado(status)
        contagem[e] += 1
        registro = {"e": e, "h": status or 0}
        # Desde quando está fora do ar (para saber se é queda recente ou link morto há tempo).
        if e == "fora":
            antes = anteriores.get(chave, {})
            seguida = antes.get("e") == "fora"
            registro["desde"] = antes.get("desde") if seguida and antes.get("desde") else agora.date().isoformat()
            registro["f"] = int(antes.get("f", 1)) + 1 if seguida else 1
        saida[chave] = registro

    SAUDE.parent.mkdir(exist_ok=True)
    SAUDE.write_text(json.dumps({
        "conferida_em": agora.isoformat(), "resumo": {"testadas": len(urls), **contagem}, "apis": saida,
    }, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

    minutos = round((time.time() - inicio) / 60, 1)
    anexar_csv(HISTORICO, CAMPOS_HISTORICO, [{
        "data_hora_brasilia": agora.astimezone(ZoneInfo("America/Sao_Paulo")).strftime("%Y-%m-%d %H:%M:%S"),
        "testadas": len(urls), **contagem, "minutos": minutos, "fontes_fora_do_ar": "; ".join(falhas),
    }])
    print(f"{len(urls)} APIs testadas em {minutos} min: {contagem['online']} online, "
          f"{contagem['fora']} fora do ar, {contagem['incerto']} sem confirmação")
    return 0


if __name__ == "__main__":
    sys.exit(main())
