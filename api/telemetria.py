"""POST /api/telemetria: recebe um lote de eventos anônimos do site e guarda no GitHub.

Cada lote vira um arquivo novo em telemetria/brutos/AAAA-MM-DD/, gravado pela API de conteúdo do GitHub
(um commit por lote, sem conflito entre visitas ao mesmo tempo). Todo dia o robô junta os brutos e
reescreve os CSVs da pasta telemetria/ (robo/telemetria.py).

Precisa da variável de ambiente TELEMETRIA_GITHUB_TOKEN no Vercel: um token "fine-grained" com acesso só
a RodrigoAiosa/AtlasAPI e permissão Contents: Read and write. Sem ela, o lote é aceito e descartado.

Não grava IP, cabeçalhos nem nada que identifique o visitante.
"""
import base64
import datetime as dt
import json
import os
import re
import sys
import urllib.request
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import web_api  # noqa: E402

REPOSITORIO = os.environ.get("TELEMETRIA_REPOSITORIO", "RodrigoAiosa/AtlasAPI")
RAMO = os.environ.get("TELEMETRIA_RAMO", "main")
ORIGENS = ("atlasapi-delta.vercel.app", "localhost", "127.0.0.1")
TIPOS = {"sessao_inicio", "abrir_aba", "busca", "filtro_categoria", "clique_api", "copiar", "abrir_kit", "sub_aba",
         "ver_script", "baixar", "mudar_idioma", "esconder_fora", "cta_montador", "montador_kit", "erro"}
CAMPOS_LOTE = {"idioma": 5, "dispositivo": 12, "sistema": 12, "navegador": 12, "origem": 80,
               "utm_source": 60, "utm_medium": 60, "utm_campaign": 60, "utm_content": 60}
ID = re.compile(r"^[A-Za-z0-9]{8,32}$")


def _texto(valor, limite: int) -> str:
    return re.sub(r"[\r\n\t]+", " ", str(valor if valor is not None else "")).strip()[:limite]


def limpar(lote: dict) -> dict | None:
    """Só o que o site manda, com tamanho limitado; o resto é descartado."""
    if not ID.match(str(lote.get("visitante", ""))) or not ID.match(str(lote.get("sessao", ""))):
        return None
    try:
        agora_cliente, inicio = int(lote.get("agora")), int(lote.get("inicio"))
    except (TypeError, ValueError):
        return None
    recebido = dt.datetime.now(dt.timezone.utc)
    # Hora de cada evento pela hora do servidor: o relógio do visitante pode estar errado.
    def quando(ts) -> str:
        try:
            atraso = max(0, agora_cliente - int(ts))
        except (TypeError, ValueError):
            atraso = 0
        return (recebido - dt.timedelta(milliseconds=min(atraso, 86_400_000))).isoformat(timespec="seconds")
    eventos = []
    for e in (lote.get("eventos") or [])[:300]:
        if not isinstance(e, dict) or e.get("tipo") not in TIPOS:
            continue
        eventos.append({"data_hora_utc": quando(e.get("ts")), "ordem": int(e.get("ordem") or 0) if str(e.get("ordem", "")).isdigit() else 0,
                        "tipo": e["tipo"], "aba": _texto(e.get("aba"), 20), "alvo": _texto(e.get("alvo"), 120),
                        "valor": _texto(e.get("valor"), 120), "detalhe": _texto(e.get("detalhe"), 200)})
    if not eventos:
        return None
    limpo = {"visitante_id": lote["visitante"], "sessao_id": lote["sessao"], "recebido_utc": recebido.isoformat(timespec="seconds"),
             "inicio_utc": quando(inicio), "largura_tela": int(lote.get("largura") or 0) if str(lote.get("largura", "")).isdigit() else 0}
    for campo, limite in CAMPOS_LOTE.items():
        limpo[campo] = _texto(lote.get(campo), limite)
    limpo["eventos"] = eventos
    return limpo


def guardar(limpo: dict) -> bool:
    token = os.environ.get("TELEMETRIA_GITHUB_TOKEN", "")
    if not token:
        return False
    agora = dt.datetime.now(dt.timezone.utc)
    caminho = f"telemetria/brutos/{agora:%Y-%m-%d}/{agora:%H%M%S%f}-{limpo['sessao_id'][:8]}.json"
    corpo = json.dumps({
        "message": f"Telemetria: lote {limpo['sessao_id'][:8]} ({len(limpo['eventos'])} eventos)",
        "content": base64.b64encode(json.dumps(limpo, ensure_ascii=False).encode("utf-8")).decode("ascii"),
        "branch": RAMO,
        "committer": {"name": "telemetria-atlasapi", "email": "41898282+github-actions[bot]@users.noreply.github.com"},
    }).encode("utf-8")
    pedido = urllib.request.Request(f"https://api.github.com/repos/{REPOSITORIO}/contents/{caminho}", data=corpo, method="PUT",
                                    headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                             "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "atlasapi-telemetria"})
    try:
        with urllib.request.urlopen(pedido, timeout=8) as resposta:
            return resposta.status in (200, 201)
    except Exception as erro:  # noqa: BLE001 - a telemetria nunca derruba o site
        print(f"telemetria: falha ao gravar no GitHub: {erro}")
        return False


class handler(web_api.Base):
    def do_POST(self):
        origem = urlsplit(self.headers.get("Origin") or self.headers.get("Referer") or "").hostname or ""
        if origem not in ORIGENS and not (origem.startswith("atlasapi") and origem.endswith(".vercel.app")):
            self.json({"erro": "origem"}, status=403)
            return
        tamanho = int(self.headers.get("Content-Length") or 0)
        if tamanho <= 0 or tamanho > 64_000:
            self.json({"erro": "tamanho"}, status=413)
            return
        try:
            lote = json.loads(self.rfile.read(tamanho).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            lote = None
        limpo = limpar(lote) if isinstance(lote, dict) else None
        if limpo:
            guardar(limpo)
        self.send_response(204)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
