"""Smoke test HTTP: cadastro/login, relato, link de testes, respostas e relatorio final."""
from __future__ import annotations

import http.cookiejar
import json
import sys
import urllib.error
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8090"
CODIGO = "PSI-SMK-001"
SENHA = "senha-smoke-123"

jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def request(method: str, path: str, corpo: dict | None = None):
    dados = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    requisicao = urllib.request.Request(
        BASE + path,
        data=dados,
        headers={"Content-Type": "application/json"},
        method=method,
    )
    try:
        with opener.open(requisicao, timeout=180) as resposta:
            return resposta.status, resposta.read(), resposta.headers
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), exc.headers


def post_json(path: str, corpo: dict) -> tuple[int, dict]:
    status, corpo_bytes, _ = request("POST", path, corpo)
    return status, json.loads(corpo_bytes or b"{}")


status, corpo = post_json("/v1/auth/registrar", {"codigo": CODIGO, "senha": SENHA})
print("registrar:", status, "| codigo:", corpo.get("codigo"))
if status == 409:
    status, corpo = post_json("/v1/auth/login", {"codigo": CODIGO, "senha": SENHA})
    print("login:", status, "| codigo:", corpo.get("codigo"))
if status >= 400:
    raise SystemExit(f"Falha no login: {corpo}")

status, corpo = post_json(
    "/v1/casos",
    {
        "relatos": [
            "Faz meses que chego ao trabalho exausto e cinico. Meu chefe cobra metas "
            "impossiveis e perdi o entusiasmo pelo que faco.",
        ],
        "consentimento": True,
        "codigo_paciente": "PAC-0001",
    },
)
print("caso:", status, "|", corpo.get("id"), "| decisao:", corpo["triagem"]["decisao"])
caso_id = corpo["id"]
convite = corpo.get("convite") or {}
print("link do paciente:", convite.get("link"), "| expira:", convite.get("expira_em"))

status, corpo_bytes, _ = request("GET", f"/v1/casos/{caso_id}/relatorio?formato=md")
print("relatorio antes das respostas:", status, "|", corpo_bytes.decode("utf-8", "ignore")[:90])

status, corpo_bytes, _ = request("GET", f"/v1/publico/testes/{convite['token']}")
print("itens publicos:", status)

respostas = {
    "testes": [
        {
            "instrumento": "bat",
            "respostas": {i: 4 for i in range(1, 24)},
            "respostas_secundarias": {i: 3 for i in range(1, 11)},
        }
    ]
}
status, corpo = post_json(f"/v1/publico/testes/{convite['token']}", respostas)
print("respostas do paciente:", status, "|", corpo.get("mensagem"))

status, corpo_bytes, _ = request("GET", f"/v1/casos/{caso_id}")
caso = json.loads(corpo_bytes)
print("respostas registradas em:", caso.get("respostas_paciente_em"))

status, markdown_bytes, _ = request("GET", f"/v1/casos/{caso_id}/relatorio?formato=md")
markdown = markdown_bytes.decode("utf-8")
print("relatorio final:", status, "| bytes:", len(markdown))
print(markdown[:140])

status, corpo_bytes, cabecalhos = request(
    "GET", f"/v1/casos/{caso_id}/relatorio?formato=md&download=true"
)
print("download:", status, "|", cabecalhos.get("Content-Disposition"))

status, corpo_bytes, cabecalhos = request(
    "GET", f"/v1/casos/{caso_id}/relatorio?formato=pdf&download=true"
)
print(
    "download pdf:",
    status,
    "|",
    cabecalhos.get("Content-Disposition"),
    "|",
    cabecalhos.get("Content-Type"),
    "| bytes:",
    len(corpo_bytes),
    "| inicio:",
    corpo_bytes[:8],
)

status, corpo = post_json(
    "/v1/casos",
    {
        "relatos": ["Atendimento feito pela psicologa CRP 06/12345, paciente exausto."],
        "consentimento": True,
        "codigo_paciente": "PAC-TESTE",
    },
)
print("relato com CRP:", status, "|", corpo.get("detail"))
