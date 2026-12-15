"""Configuracao central do perAI."""

from __future__ import annotations

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]

DATA = RAIZ / "data"
KB_PATH = DATA / "knowledge" / "kb.json"
INDICE_PDF = DATA / "knowledge" / "trechos.json"
MODELO_DIR = DATA / "artifacts"
MODELO_PATH = MODELO_DIR / "modelo_burnout.npz"
REGISTRY_PATH = MODELO_DIR / "registry.json"
CASOS_DIR = DATA / "casos"
AUDITORIA = DATA / "casos" / "auditoria.jsonl"
CREDENCIAIS_PATH = Path(os.environ.get("PERAI_CREDENCIAIS", str(DATA / "psicologos.json")))

# Autenticacao do psicologo (credenciais locais, senha com hash+salt)
COOKIE_SESSAO = "perai_sessao"
SESSAO_TTL_HORAS = int(os.environ.get("PERAI_SESSAO_HORAS", "8"))
SENHA_MIN = 8
SENHA_MAX = 128
MAX_TENTATIVAS_LOGIN = 5
JANELA_TENTATIVAS_S = 300

# Anexos PDF de relatos (processados em memoria, nunca gravados)
PDF_MAX_BYTES = int(os.environ.get("PERAI_PDF_MAX_BYTES", str(5 * 1024 * 1024)))
PDF_MAX_PAGINAS = int(os.environ.get("PERAI_PDF_MAX_PAGINAS", "10"))
CONVITE_TTL_DIAS = int(os.environ.get("PERAI_CONVITE_DIAS", "7"))

# Retencao: por padrao o sistema NAO grava casos em disco (modo sem retencao).
# Defina PERAI_PERSISTIR=1 para habilitar a persistencia local em data/casos.
_FLAG_PERSISTIR = os.environ.get("PERAI_PERSISTIR", "0").strip().lower()
PERSISTIR = _FLAG_PERSISTIR in {"1", "true", "sim", "yes", "on"}
RETENCAO_DIAS = int(os.environ.get("PERAI_RETENCAO_DIAS", "0") or 0)

ROTULOS = ("sim", "nao", "ambiguo")
ROTULO_PT = {"sim": "compativel com suspeita", "nao": "nao compativel", "ambiguo": "ambiguo"}

# Pesos do MLP
MLP_HIDDEN = (64, 32)
MLP_EPOCHS = 220
MLP_LR = 3e-3
MLP_L2 = 1e-3
SEED = 42
VAL_FRACAO = 0.15
TESTE_FRACAO = 0.15

# Vetorizacao por hashing (interpretavel por token)
HASH_DIM = 2048

# LLM (opcional). Sem provedor configurado o sistema usa o modo offline.
LLM_PROVIDER = os.environ.get("PERAI_LLM_PROVIDER", "auto").lower()
LLM_MODEL = os.environ.get("PERAI_LLM_MODEL", "qwen3:1.7b")
LLM_BASE_URL = os.environ.get("PERAI_LLM_BASE_URL", "http://127.0.0.1:11434")
LLM_API_KEY = os.environ.get("PERAI_LLM_API_KEY", "")
LLM_TIMEOUT = float(os.environ.get("PERAI_LLM_TIMEOUT", "120"))
LLM_MAX_TOKENS = int(os.environ.get("PERAI_LLM_MAX_TOKENS", "350"))

# Custo estimado por 1k tokens (USD) - apenas para monitoramento no MVP.
CUSTO_POR_1K_TOKENS = float(os.environ.get("PERAI_CUSTO_1K", "0.0"))

APP_NOME = "perAI - triagem assistida de burnout"
VERSAO_API = "v1"

AVISO_LEGAL = (
    "Ferramenta de apoio a decisao: os resultados gerados por IA nao substituem "
    "sua analise criteriosa, julgamento clinico e responsabilidade etica na "
    "avaliacao do caso. Nao coleta CPF, CNPJ, cartao, telefone, e-mail, @ ou URL: "
    "a identificacao e feita apenas por codigos de paciente e de psicologo."
)
