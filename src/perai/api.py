"""API HTTP (FastAPI) do perAI, com cadastro/login do psicologo."""

from __future__ import annotations

import base64
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from pydantic import BaseModel, Field

from . import config, instrumentos, llm, monitor
from .agentes import Orquestrador
from .auth import CREDENCIAIS, LIMITADOR, SESSOES, CodigoJaExiste
from .exportacao import salvar_pdf
from .knowledge import BaseConhecimento, carregar_kb
from .nn import ModeloTriagem
from .pdf import extrair_texto_pdf
from .pdf_relatorio import gerar_pdf_relatorio
from .relatorio import nome_arquivo
from .storage import criar_armazenamento

ESTADO: dict[str, Any] = {}
WEB = Path(__file__).resolve().parents[2] / "web"


def _carregar() -> Orquestrador:
    if "orquestrador" in ESTADO:
        return ESTADO["orquestrador"]
    if not config.MODELO_PATH.exists():
        raise RuntimeError(
            "Modelo ausente. Rode: python scripts/train_model.py (depois de build_kb.py)."
        )
    modelo = ModeloTriagem.carregar(config.MODELO_PATH)
    kb = BaseConhecimento(carregar_kb())
    ESTADO["orquestrador"] = Orquestrador(modelo, kb, criar_armazenamento())
    ESTADO["kb"] = kb
    return ESTADO["orquestrador"]


@asynccontextmanager
async def lifespan(_: FastAPI):
    _carregar()
    yield


app = FastAPI(
    title=config.APP_NOME,
    version=config.VERSAO_API,
    description=config.AVISO_LEGAL,
    lifespan=lifespan,
)


class RegistroEntrada(BaseModel):
    codigo: str = Field(..., min_length=3, max_length=32, description="Codigo pseudonimo do psicologo")
    senha: str = Field(..., min_length=1, max_length=config.SENHA_MAX)


class LoginEntrada(BaseModel):
    codigo: str = Field(..., min_length=1, max_length=32)
    senha: str = Field(..., min_length=1, max_length=config.SENHA_MAX)


class ArquivoPDF(BaseModel):
    nome: str = Field(default="anexo.pdf", max_length=120)
    conteudo_base64: str = Field(..., description="Conteudo do PDF em base64")


class CasoEntrada(BaseModel):
    relatos: list[str] = Field(
        default_factory=list,
        max_length=3,
        description="Relatos escritos (opcional se houver PDF anexado)",
    )
    arquivos_pdf: list[ArquivoPDF] = Field(
        default_factory=list,
        max_length=3,
        description="Relatos em PDF (opcional; processados em memoria e descartados)",
    )
    consentimento: bool = Field(..., description="Consentimento informado registrado")
    codigo_paciente: str = Field(
        ...,
        min_length=3,
        max_length=32,
        description="Codigo pseudonimo do paciente (sem nome, CPF ou outro dado pessoal)",
    )

class TesteEntrada(BaseModel):
    instrumento: str
    respostas: dict[int, float]
    respostas_secundarias: dict[int, float] | None = None
    reduzida: bool = False


class TestesEntrada(BaseModel):
    testes: list[TesteEntrada] = Field(..., min_length=1)


class SalvarPdfEntrada(BaseModel):
    pasta: str = Field(
        default="data/relatorios",
        max_length=260,
        description="Pasta de destino (dentro do projeto ou da pasta do usuario)",
    )


def psicologo_logado(request: Request) -> str:
    codigo = SESSOES.obter(request.cookies.get(config.COOKIE_SESSAO))
    if not codigo:
        raise HTTPException(status_code=401, detail="Sessao expirada. Entre novamente.")
    return codigo


def _definir_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        config.COOKIE_SESSAO,
        token,
        max_age=config.SESSAO_TTL_HORAS * 3600,
        httponly=True,
        samesite="lax",
        path="/",
    )


@app.post("/v1/auth/registrar", status_code=201)
def registrar(entrada: RegistroEntrada, response: Response) -> dict:
    try:
        codigo = CREDENCIAIS.registrar(entrada.codigo, entrada.senha)
    except CodigoJaExiste as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    token = SESSOES.criar(codigo)
    _definir_cookie(response, token)
    monitor.inc("cadastros")
    return {"codigo": codigo, "expira_em_horas": config.SESSAO_TTL_HORAS}


@app.post("/v1/auth/login")
def login(entrada: LoginEntrada, response: Response) -> dict:
    codigo = entrada.codigo.strip()
    if LIMITADOR.bloqueado(codigo):
        raise HTTPException(
            status_code=429,
            detail="Muitas tentativas de login. Aguarde alguns minutos e tente novamente.",
        )
    if not CREDENCIAIS.autenticar(codigo, entrada.senha):
        LIMITADOR.falha(codigo)
        raise HTTPException(status_code=401, detail="Codigo ou senha invalidos.")
    LIMITADOR.limpar(codigo)
    token = SESSOES.criar(codigo)
    _definir_cookie(response, token)
    monitor.inc("logins")
    return {"codigo": codigo, "expira_em_horas": config.SESSAO_TTL_HORAS}


@app.post("/v1/auth/logout")
def logout(request: Request, response: Response) -> dict:
    SESSOES.encerrar(request.cookies.get(config.COOKIE_SESSAO))
    response.delete_cookie(config.COOKIE_SESSAO, path="/")
    return {"ok": True}


@app.get("/v1/auth/eu")
def eu(codigo: str = Depends(psicologo_logado)) -> dict:
    return {"codigo": codigo, "expira_em_horas": config.SESSAO_TTL_HORAS}


@app.get("/health")
def saude() -> dict:
    return {
        "status": "ok",
        "app": config.APP_NOME,
        "versao": config.VERSAO_API,
        "modelo": Path(config.MODELO_PATH).exists(),
        "persistencia": ESTADO["orquestrador"].storage.modo,
        "privacidade": {
            "coleta_identificadores": False,
            "campos_identificacao": ["codigo_paciente", "codigo_psicologo"],
        },
        "auth": {"cadastro_aberto": True, "sessoes_em_memoria": True},
        "llm": llm.status(),
    }


@app.get("/metrics", response_class=PlainTextResponse)
def metricas() -> str:
    return monitor.formato_prometheus()


@app.get("/v1/instrumentos")
def listar_instrumentos() -> list[dict]:
    return instrumentos.listar()


@app.get("/v1/instrumentos/{instrumento_id}")
def detalhar_instrumento(instrumento_id: str) -> dict:
    instrumento = instrumentos.INSTRUMENTOS.get(instrumento_id)
    if instrumento is None:
        raise HTTPException(status_code=404, detail="Instrumento nao encontrado.")
    return instrumento.para_dict()


@app.get("/v1/llm/status")
def status_llm() -> dict:
    return llm.status()


@app.get("/v1/casos")
def listar_casos(
    limite: int = Query(20, ge=1, le=200),
    psicologo: str = Depends(psicologo_logado),
) -> list[dict]:
    return _carregar().storage.listar(limite=limite, codigo_psicologo=psicologo)


@app.post("/v1/casos", status_code=201)
def abrir_caso(entrada: CasoEntrada, psicologo: str = Depends(psicologo_logado)) -> dict:
    textos = [t for t in entrada.relatos if t.strip()]
    for arquivo in entrada.arquivos_pdf:
        try:
            conteudo = base64.b64decode(arquivo.conteudo_base64.strip(), validate=True)
        except Exception as exc:  # noqa: BLE001 - base64 invalido
            raise HTTPException(status_code=400, detail=f"Arquivo {arquivo.nome} invalido.") from exc
        try:
            textos.append(extrair_texto_pdf(conteudo, arquivo.nome))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not 1 <= len(textos) <= 3:
        raise HTTPException(
            status_code=400,
            detail="Envie entre 1 e 3 relatos, escritos ou em PDF.",
        )
    try:
        caso = _carregar().abrir_caso(
            textos,
            entrada.consentimento,
            entrada.codigo_paciente,
            psicologo,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _resumo_caso(caso)


@app.post("/v1/casos/{caso_id}/convite")
def criar_convite(caso_id: str, psicologo: str = Depends(psicologo_logado)) -> dict:
    _caso_do_psicologo(caso_id, psicologo)
    try:
        caso = _carregar().criar_convite(caso_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _resumo_caso(caso)


@app.get("/v1/publico/testes/{token}")
def testes_publicos(token: str) -> dict:
    caso = _carregar().caso_por_token(token)
    if caso is None:
        raise HTTPException(status_code=404, detail="Link invalido.")
    convite = caso.get("convite") or {}
    if convite.get("usado_em"):
        return {"respondido": True, "mensagem": "Este formulario ja foi respondido."}
    if _convite_expirado(convite):
        raise HTTPException(status_code=410, detail="Link expirado. Solicite um novo link ao psicologo.")
    instrumentos_pedidos = []
    for sugerido in caso["triagem"]["instrumentos_sugeridos"]:
        instrumento = instrumentos.INSTRUMENTOS[sugerido["id"]]
        instrumentos_pedidos.append(
            {
                "id": instrumento.id,
                "nome": instrumento.nome,
                "versao": sugerido.get("versao", instrumento.versao),
                "escala": instrumento.escala,
                "subescalas": instrumento.subescalas,
                "itens": [i.__dict__ for i in instrumento.itens],
                "secundarias": [i.__dict__ for i in instrumento.secundarias],
            }
        )
    return {
        "respondido": False,
        "codigo_paciente": caso.get("codigo_paciente"),
        "expira_em": convite.get("expira_em"),
        "instrumentos": instrumentos_pedidos,
    }


@app.post("/v1/publico/testes/{token}")
def responder_testes_publicos(token: str, entrada: TestesEntrada) -> dict:
    try:
        _carregar().registrar_respostas(token, [t.model_dump() for t in entrada.testes])
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "mensagem": "Respostas registradas. O psicologo fara a analise."}


@app.get("/v1/casos/{caso_id}")
def detalhar_caso(caso_id: str, psicologo: str = Depends(psicologo_logado)) -> dict:
    return _caso_do_psicologo(caso_id, psicologo)


@app.post("/v1/casos/{caso_id}/testes")
def aplicar_testes(
    caso_id: str,
    entrada: TestesEntrada,
    psicologo: str = Depends(psicologo_logado),
) -> dict:
    _caso_do_psicologo(caso_id, psicologo)
    try:
        caso = _carregar().aplicar_testes(caso_id, [t.model_dump() for t in entrada.testes])
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _resumo_caso(caso)


@app.get("/v1/casos/{caso_id}/relatorio")
def obter_relatorio(
    caso_id: str,
    formato: str = Query("json", pattern="^(json|md|pdf)$"),
    download: bool = Query(
        False,
        description="Quando true, responde como anexo (Content-Disposition) para baixar o arquivo.",
    ),
    psicologo: str = Depends(psicologo_logado),
):
    _caso_do_psicologo(caso_id, psicologo)
    try:
        caso = _carregar().gerar_relatorio(caso_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        status = 409 if "Aguardando respostas" in str(exc) else 400
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    cabecalhos = (
        {"Content-Disposition": f'attachment; filename="{nome_arquivo(caso_id, formato)}"'}
        if download
        else None
    )
    if formato == "md":
        return PlainTextResponse(
            caso["relatorio"]["markdown"],
            media_type="text/markdown; charset=utf-8",
            headers=cabecalhos,
        )
    if formato == "pdf":
        return Response(
            content=gerar_pdf_relatorio(caso["relatorio"]["markdown"]),
            media_type="application/pdf",
            headers=cabecalhos,
        )
    return JSONResponse(caso["relatorio"]["json"], headers=cabecalhos)


@app.post("/v1/casos/{caso_id}/relatorio/pdf/salvar")
def salvar_relatorio_pdf(
    caso_id: str,
    entrada: SalvarPdfEntrada,
    psicologo: str = Depends(psicologo_logado),
) -> dict:
    _caso_do_psicologo(caso_id, psicologo)
    try:
        caso = _carregar().gerar_relatorio(caso_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        status = 409 if "Aguardando respostas" in str(exc) else 400
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    try:
        caminho = salvar_pdf(caso["relatorio"]["markdown"], entrada.pasta, caso_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(
            status_code=403,
            detail=(
                "O servidor nao tem permissao para gravar nessa pasta. Use data/relatorios "
                "ou inicie o servidor fora do ambiente restrito (run.ps1) para salvar em "
                "Downloads/Documentos."
            ),
        ) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Nao foi possivel gravar o PDF em {entrada.pasta}: {exc}",
        ) from exc
    return {"caminho": str(caminho), "nome": caminho.name, "bytes": caminho.stat().st_size}


def _caso_do_psicologo(caso_id: str, psicologo: str) -> dict:
    caso = _carregar().detalhar(caso_id)
    if caso is None or caso.get("codigo_psicologo") != psicologo:
        raise HTTPException(status_code=404, detail="Caso nao encontrado.")
    return caso


def _convite_publico(convite: dict | None) -> dict | None:
    if not convite:
        return None
    return {**convite, "link": f"/teste/{convite.get('token')}"}


def _convite_expirado(convite: dict) -> bool:
    expira = convite.get("expira_em")
    if not expira:
        return True
    try:
        return datetime.fromisoformat(expira) <= datetime.now(timezone.utc)
    except ValueError:
        return True


def _resumo_caso(caso: dict) -> dict:
    triagem = caso.get("triagem") or {}
    return {
        "id": caso["id"],
        "etapa": caso.get("etapa"),
        "consentimento": caso.get("consentimento"),
        "codigo_paciente": caso.get("codigo_paciente"),
        "codigo_psicologo": caso.get("codigo_psicologo"),
        "convite": _convite_publico(caso.get("convite")),
        "respostas_paciente_em": caso.get("respostas_paciente_em"),
        "modelo_versao": caso.get("modelo_versao"),
        "triagem": {
            k: triagem.get(k)
            for k in (
                "suspeita_burnout",
                "probabilidades_agregadas",
                "vinculo_trabalho",
                "decisao",
                "proximo_passo",
                "confianca",
                "score_composto",
                "instrumentos_sugeridos",
                "diferenciais_considerados",
                "alertas",
                "encaminhamento_psiquiatrico",
                "risco",
                "dependencia",
                "por_relato",
            )
        },
        "testes": caso.get("testes", []),
        "trace": caso.get("trace", []),
    }


def _pagina(nome: str) -> HTMLResponse:
    pagina = WEB / nome
    if not pagina.exists():
        raise HTTPException(status_code=500, detail=f"Pagina ausente: {nome}")
    return HTMLResponse(pagina.read_text(encoding="utf-8"))


@app.get("/", response_class=HTMLResponse)
def inicio(request: Request):
    if not SESSOES.obter(request.cookies.get(config.COOKIE_SESSAO)):
        return RedirectResponse("/entrar", status_code=303)
    return _pagina("index.html")


@app.get("/entrar", response_class=HTMLResponse)
def pagina_entrar(request: Request):
    if SESSOES.obter(request.cookies.get(config.COOKIE_SESSAO)):
        return RedirectResponse("/", status_code=303)
    return _pagina("entrar.html")


@app.get("/cadastrar", response_class=HTMLResponse)
def pagina_cadastrar(request: Request):
    if SESSOES.obter(request.cookies.get(config.COOKIE_SESSAO)):
        return RedirectResponse("/", status_code=303)
    return _pagina("cadastrar.html")


@app.get("/teste/{token}", response_class=HTMLResponse)
def pagina_teste(token: str):
    return _pagina("teste.html")
