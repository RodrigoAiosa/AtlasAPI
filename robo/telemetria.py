"""Junta os lotes de telemetria (telemetria/brutos/**.json) e reescreve os CSVs da pasta telemetria/.

Roda todo dia junto com o robô de APIs. Os CSVs são refeitos do zero a partir dos brutos, então
podem ser apagados e recriados a qualquer momento. Datas e horas no horário de Brasília.

Tabelas (todas com sessao_id para relacionar):
  sessoes.csv        uma linha por visita
  eventos.csv        tudo o que aconteceu, evento a evento
  buscas.csv         termos buscados no catálogo e quantos resultados deram
  cliques_api.csv    APIs abertas a partir do site
  kits.csv           o que foi feito com cada kit do Power BI
  downloads.csv      projetos e arquivos baixados
  erros.csv          erros no navegador
  resumo_diario.csv  números do dia
  dicionario.csv     o que significa cada coluna
"""
from __future__ import annotations

import csv
import datetime as dt
import json
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "telemetria"
BRUTOS = PASTA / "brutos"
FUSO = ZoneInfo("America/Sao_Paulo")

TABELAS = {
    "sessoes": ["sessao_id", "visitante_id", "novo_visitante", "data", "inicio_brasilia", "fim_brasilia", "duracao_s",
                "idioma", "dispositivo", "sistema", "navegador", "largura_tela", "origem", "utm_source", "utm_medium",
                "utm_campaign", "utm_content", "aba_entrada", "eventos", "abas_vistas", "buscas", "cliques_api",
                "copias", "downloads", "erros"],
    "eventos": ["data_hora_brasilia", "data", "hora", "sessao_id", "visitante_id", "ordem", "tipo", "aba", "alvo", "valor", "detalhe"],
    "buscas": ["data_hora_brasilia", "data", "sessao_id", "termo", "resultados", "sem_resultado"],
    "cliques_api": ["data_hora_brasilia", "data", "sessao_id", "api", "dominio", "local", "categoria"],
    "kits": ["data_hora_brasilia", "data", "sessao_id", "kit_id", "acao", "detalhe"],
    "downloads": ["data_hora_brasilia", "data", "sessao_id", "tipo", "arquivo", "kits", "quantidade_kits"],
    "erros": ["data_hora_brasilia", "data", "sessao_id", "origem", "mensagem", "aba"],
    "resumo_diario": ["data", "visitantes", "novos_visitantes", "sessoes", "duracao_media_s", "eventos", "buscas",
                      "buscas_sem_resultado", "cliques_api", "copias", "kits_abertos", "downloads", "projetos_powerbi", "erros"],
}

DICIONARIO = [
    ("sessoes", "sessao_id", "texto", "Código aleatório da visita (uma aba do navegador)."),
    ("sessoes", "visitante_id", "texto", "Código aleatório guardado no navegador; não identifica a pessoa."),
    ("sessoes", "novo_visitante", "0/1", "1 na primeira visita registrada desse visitante."),
    ("sessoes", "data", "data", "Dia do início da visita (Brasília)."),
    ("sessoes", "inicio_brasilia", "data e hora", "Quando a visita começou."),
    ("sessoes", "fim_brasilia", "data e hora", "Último evento registrado da visita."),
    ("sessoes", "duracao_s", "número", "Segundos entre o início e o último evento."),
    ("sessoes", "idioma", "texto", "Idioma do site: pt ou en."),
    ("sessoes", "dispositivo", "texto", "computador, celular ou tablet."),
    ("sessoes", "sistema", "texto", "Windows, macOS, Android, iOS, Linux ou outro."),
    ("sessoes", "navegador", "texto", "Chrome, Edge, Firefox, Safari, Opera ou outro."),
    ("sessoes", "largura_tela", "número", "Largura da janela em pixels."),
    ("sessoes", "origem", "texto", "Site de onde a pessoa veio (vazio = acesso direto)."),
    ("sessoes", "utm_source", "texto", "Etiqueta utm_source do link de campanha (ex.: linkedin, whatsapp)."),
    ("sessoes", "utm_medium", "texto", "Etiqueta utm_medium do link de campanha."),
    ("sessoes", "utm_campaign", "texto", "Etiqueta utm_campaign do link de campanha."),
    ("sessoes", "utm_content", "texto", "Etiqueta utm_content do link de campanha."),
    ("sessoes", "aba_entrada", "texto", "Aba aberta ao entrar: catalogo, kits, montador ou python."),
    ("sessoes", "eventos", "número", "Total de eventos da visita."),
    ("sessoes", "abas_vistas", "texto", "Abas abertas na visita, sem repetir."),
    ("sessoes", "buscas", "número", "Buscas feitas no catálogo."),
    ("sessoes", "cliques_api", "número", "APIs abertas a partir do site."),
    ("sessoes", "copias", "número", "Códigos copiados."),
    ("sessoes", "downloads", "número", "Arquivos baixados."),
    ("sessoes", "erros", "número", "Erros no navegador."),
    ("eventos", "tipo", "texto", "sessao_inicio, abrir_aba, busca, filtro_categoria, clique_api, copiar, ver_script, abrir_kit, sub_aba, montador_kit, baixar, mudar_idioma, esconder_fora, cta_montador ou erro."),
    ("eventos", "ordem", "número", "Posição do evento dentro da visita."),
    ("eventos", "aba", "texto", "Aba do site em que o evento aconteceu."),
    ("eventos", "alvo", "texto", "Em que o evento foi feito: nome da API, aba, categoria, kit ou arquivo."),
    ("eventos", "valor", "texto", "Valor do evento: termo buscado, domínio da API, kit, 0/1 de uma opção, tipo de download."),
    ("eventos", "detalhe", "texto", "Informação extra: resultados da busca, local do clique, kits do projeto, mensagem de erro."),
    ("buscas", "termo", "texto", "O que foi digitado (minúsculas, até 60 caracteres), depois de 1,5 s sem digitar."),
    ("buscas", "resultados", "número", "Quantas APIs a busca mostrou."),
    ("buscas", "sem_resultado", "0/1", "1 quando a busca não achou nada."),
    ("cliques_api", "api", "texto", "Nome da API aberta."),
    ("cliques_api", "dominio", "texto", "Domínio do link aberto."),
    ("cliques_api", "local", "texto", "destaque (APIs em destaque) ou lista (resultados e categorias)."),
    ("cliques_api", "categoria", "texto", "Categoria da API."),
    ("kits", "kit_id", "texto", "Código do kit (ex.: bcb, ipca, renda_municipios)."),
    ("kits", "acao", "texto", "abrir, ver_m, ver_py, ver_modelo, ver_previa, copiar_m, copiar_python, copiar_dax, montador_marcar, montador_desmarcar, baixar_csv."),
    ("downloads", "tipo", "texto", "projeto_powerbi, projeto_python ou csv_previa."),
    ("downloads", "kits", "texto", "Kits incluídos, separados por espaço."),
    ("downloads", "quantidade_kits", "número", "Quantos kits o arquivo tem."),
    ("erros", "origem", "texto", "js (erro de script) ou promessa (erro em tarefa assíncrona)."),
    ("erros", "mensagem", "texto", "Mensagem do erro, até 200 caracteres."),
    ("resumo_diario", "visitantes", "número", "Visitantes diferentes no dia."),
    ("resumo_diario", "novos_visitantes", "número", "Visitantes cuja primeira visita foi nesse dia."),
    ("resumo_diario", "sessoes", "número", "Visitas no dia."),
    ("resumo_diario", "duracao_media_s", "número", "Duração média das visitas, em segundos."),
    ("resumo_diario", "projetos_powerbi", "número", "Projetos Power BI baixados no Montador."),
]
COPIAS = {"kitM": "copiar_m", "kitPy": "copiar_python", "kitDax": "copiar_dax"}
SUBS = {"m": "ver_m", "py": "ver_py", "modelo": "ver_modelo", "previa": "ver_previa"}


def _brasilia(iso: str) -> dt.datetime:
    return dt.datetime.fromisoformat(iso).astimezone(FUSO).replace(tzinfo=None)


def _fmt(momento: dt.datetime) -> str:
    return momento.strftime("%Y-%m-%d %H:%M:%S")


def ler_lotes() -> list[dict]:
    lotes = []
    for arquivo in sorted(BRUTOS.rglob("*.json")):
        try:
            lote = json.loads(arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(lote, dict) and lote.get("sessao_id") and lote.get("eventos"):
            lotes.append(lote)
    return lotes


def montar(lotes: list[dict]) -> dict[str, list[dict]]:
    linhas = {nome: [] for nome in TABELAS}
    sessoes: dict[str, dict] = {}
    vistos: set[tuple] = set()  # o mesmo evento pode chegar duas vezes (reenvio do navegador)
    for lote in lotes:
        sid = lote["sessao_id"]
        s = sessoes.setdefault(sid, {
            "sessao_id": sid, "visitante_id": lote["visitante_id"], "inicio": _brasilia(lote["inicio_utc"]),
            "fim": _brasilia(lote["inicio_utc"]), "abas": [], "aba_entrada": "", "contagem": defaultdict(int),
            **{c: lote.get(c, "") for c in ("idioma", "dispositivo", "sistema", "navegador", "largura_tela", "origem",
                                             "utm_source", "utm_medium", "utm_campaign", "utm_content")}})
        for chave in ("origem", "utm_source", "utm_medium", "utm_campaign", "utm_content"):
            s[chave] = s[chave] or lote.get(chave, "")
        for e in lote["eventos"]:
            if (sid, e["ordem"], e["tipo"]) in vistos:
                continue
            vistos.add((sid, e["ordem"], e["tipo"]))
            quando = _brasilia(e["data_hora_utc"])
            s["inicio"], s["fim"] = min(s["inicio"], quando), max(s["fim"], quando)
            base = {"data_hora_brasilia": _fmt(quando), "data": quando.date().isoformat(), "sessao_id": sid}
            linhas["eventos"].append({**base, "hora": quando.hour, "visitante_id": s["visitante_id"], "ordem": e["ordem"],
                                      "tipo": e["tipo"], "aba": e["aba"], "alvo": e["alvo"], "valor": e["valor"], "detalhe": e["detalhe"]})
            tipo, c = e["tipo"], s["contagem"]
            c["eventos"] += 1
            if tipo in ("sessao_inicio", "abrir_aba"):
                aba = e["alvo"] or e["aba"]
                if tipo == "sessao_inicio" and not s["aba_entrada"]:
                    s["aba_entrada"] = aba
                if aba and aba not in s["abas"]:
                    s["abas"].append(aba)
            elif tipo == "busca":
                c["buscas"] += 1
                resultados = int(e["detalhe"]) if e["detalhe"].isdigit() else 0
                linhas["buscas"].append({**base, "termo": e["valor"], "resultados": resultados, "sem_resultado": int(resultados == 0)})
            elif tipo == "clique_api":
                c["cliques_api"] += 1
                local, _, categoria = e["detalhe"].partition("|")
                linhas["cliques_api"].append({**base, "api": e["alvo"], "dominio": e["valor"], "local": local, "categoria": categoria})
            elif tipo == "copiar":
                c["copias"] += 1
                if e["alvo"] in COPIAS:
                    linhas["kits"].append({**base, "kit_id": e["valor"], "acao": COPIAS[e["alvo"]], "detalhe": ""})
            elif tipo == "abrir_kit":
                linhas["kits"].append({**base, "kit_id": e["alvo"], "acao": "abrir", "detalhe": ""})
            elif tipo == "sub_aba" and e["alvo"] in SUBS:
                linhas["kits"].append({**base, "kit_id": e["valor"], "acao": SUBS[e["alvo"]], "detalhe": ""})
            elif tipo == "montador_kit":
                linhas["kits"].append({**base, "kit_id": e["alvo"], "acao": "montador_marcar" if e["valor"] == "1" else "montador_desmarcar", "detalhe": ""})
            elif tipo == "baixar":
                c["downloads"] += 1
                kits = [k for k in e["detalhe"].split() if k]
                linhas["downloads"].append({**base, "tipo": e["valor"], "arquivo": e["alvo"], "kits": " ".join(kits), "quantidade_kits": len(kits)})
                if e["valor"] == "csv_previa" and kits:
                    linhas["kits"].append({**base, "kit_id": kits[0], "acao": "baixar_csv", "detalhe": e["alvo"]})
            elif tipo == "erro":
                c["erros"] += 1
                linhas["erros"].append({**base, "origem": e["alvo"], "mensagem": e["detalhe"], "aba": e["aba"]})

    primeira_visita: dict[str, dt.datetime] = {}
    for s in sessoes.values():
        primeira_visita[s["visitante_id"]] = min(primeira_visita.get(s["visitante_id"], s["inicio"]), s["inicio"])
    for s in sorted(sessoes.values(), key=lambda x: x["inicio"]):
        c = s["contagem"]
        linhas["sessoes"].append({
            "sessao_id": s["sessao_id"], "visitante_id": s["visitante_id"],
            "novo_visitante": int(primeira_visita[s["visitante_id"]] == s["inicio"]), "data": s["inicio"].date().isoformat(),
            "inicio_brasilia": _fmt(s["inicio"]), "fim_brasilia": _fmt(s["fim"]),
            "duracao_s": int((s["fim"] - s["inicio"]).total_seconds()),
            **{k: s[k] for k in ("idioma", "dispositivo", "sistema", "navegador", "largura_tela", "origem",
                                 "utm_source", "utm_medium", "utm_campaign", "utm_content", "aba_entrada")},
            "eventos": c["eventos"], "abas_vistas": " ".join(s["abas"]), "buscas": c["buscas"], "cliques_api": c["cliques_api"],
            "copias": c["copias"], "downloads": c["downloads"], "erros": c["erros"]})

    for nome in ("eventos", "buscas", "cliques_api", "kits", "downloads", "erros"):
        linhas[nome].sort(key=lambda l: (l["data_hora_brasilia"], l["sessao_id"]))

    dias: dict[str, dict] = defaultdict(lambda: defaultdict(int))
    visitantes_dia: dict[str, set] = defaultdict(set)
    duracoes: dict[str, list] = defaultdict(list)
    for s in linhas["sessoes"]:
        d = dias[s["data"]]
        d["sessoes"] += 1
        d["novos_visitantes"] += s["novo_visitante"]
        visitantes_dia[s["data"]].add(s["visitante_id"])
        duracoes[s["data"]].append(s["duracao_s"])
    for e in linhas["eventos"]:
        d = dias[e["data"]]
        d["eventos"] += 1
        d["copias"] += e["tipo"] == "copiar"
        d["kits_abertos"] += e["tipo"] == "abrir_kit"
        d["erros"] += e["tipo"] == "erro"
    for b in linhas["buscas"]:
        dias[b["data"]]["buscas"] += 1
        dias[b["data"]]["buscas_sem_resultado"] += b["sem_resultado"]
    for cl in linhas["cliques_api"]:
        dias[cl["data"]]["cliques_api"] += 1
    for dl in linhas["downloads"]:
        dias[dl["data"]]["downloads"] += 1
        dias[dl["data"]]["projetos_powerbi"] += dl["tipo"] == "projeto_powerbi"
    for data in sorted(dias):
        d = dias[data]
        linhas["resumo_diario"].append({
            "data": data, "visitantes": len(visitantes_dia[data]), "novos_visitantes": d["novos_visitantes"],
            "sessoes": d["sessoes"], "duracao_media_s": round(sum(duracoes[data]) / len(duracoes[data])) if duracoes[data] else 0,
            **{k: d[k] for k in ("eventos", "buscas", "buscas_sem_resultado", "cliques_api", "copias", "kits_abertos",
                                 "downloads", "projetos_powerbi", "erros")}})
    return linhas


def gravar(linhas: dict[str, list[dict]]) -> None:
    PASTA.mkdir(exist_ok=True)
    for nome, campos in TABELAS.items():
        with (PASTA / f"{nome}.csv").open("w", newline="", encoding="utf-8") as arquivo:
            escritor = csv.DictWriter(arquivo, fieldnames=campos, extrasaction="ignore")
            escritor.writeheader()
            escritor.writerows(linhas[nome])
    with (PASTA / "dicionario.csv").open("w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.writer(arquivo)
        escritor.writerow(["tabela", "coluna", "tipo", "descricao"])
        comuns = [("todas", "data_hora_brasilia", "data e hora", "Quando o evento aconteceu (Brasília)."),
                  ("todas", "data", "data", "Dia do evento (Brasília)."),
                  ("todas", "sessao_id", "texto", "Liga a linha à visita em sessoes.csv."),
                  ("eventos", "hora", "número", "Hora do dia, de 0 a 23.")]
        escritor.writerows(comuns + DICIONARIO)


def main() -> int:
    lotes = ler_lotes()
    linhas = montar(lotes)
    gravar(linhas)
    print(f"Telemetria: {len(lotes)} lotes, {len(linhas['sessoes'])} visitas, {len(linhas['eventos'])} eventos.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
