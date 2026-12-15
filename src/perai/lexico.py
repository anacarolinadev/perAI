"""Lexicos de sinais clinicos (exaustao, trabalho, risco, dependencia).

Os lexicos foram construidos a partir dos datasets do projeto e da
literatura do acervo (CID-11, BAT, CBI, ECB). Sao regras de apoio, nao
criterios diagnosticos.
"""

from __future__ import annotations

import re

from .texto import normalizar

SINAIS = {
    "exaustao": [
        "exausto", "exausta", "exaustao", "esgotado", "esgotada", "esgotamento",
        "sem energia", "acabado", "acabada", "cansado", "cansada", "fadiga",
        "nao aguento mais", "esgotante", "dreno", "drenado", "drenada",
    ],
    "distanciamento": [
        "cinico", "cinica", "cinismo", "distante", "indiferente", "desligado",
        "desligada", "piloto automatico", "aversao", "nao me importo", "frieza",
        "perdi o entusiasmo", "sem motivacao", "desanimado", "desanimada",
    ],
    "cognitivo": [
        "nao consigo me concentrar", "dificuldade de concentracao", "esquecido",
        "esquecida", "distraido", "distraida", "erros", "confuso", "confusa",
        "memoria", "foco", "nao desligo a cabeca", "pensamento acelerado",
    ],
    "emocional": [
        "irritado", "irritada", "irritacao", "explosivo", "explosiva",
        "perdi o controle", "choro", "chorando", "ansioso", "ansiosa",
        "triste", "descontrole emocional", "pavio curto",
    ],
    "ineficacia": [
        "nao produzo", "inutil", "nao faco diferenca", "sem valor", "fracasso",
        "incapaz", "nao sirvo", "nao rendo", "improdutivo", "improdutiva",
        "sem proposito", "nao vejo sentido", "nada do que faco importa",
    ],
    "trabalho": [
        "trabalho", "expediente", "chefe", "chefia", "colega", "colegas",
        "plantao", "empresa", "servico", "cargo", "equipe", "meta", "metas",
        "cobranca", "sobrecarga", "turno", "professor", "professora",
        "enfermeiro", "enfermeira", "medico", "medica", "atendimento",
        "cliente", "clientes", "paciente", "pacientes", "aluno", "alunos",
        "escritorio", "producao", "prazo", "reuniao", "salario", "demissao",
    ],
    "exclusao": [
        "desde crianca", "a vida toda", "sempre fui assim", "desde a infancia",
        "luto", "morreu", "falecimento", "bebe", "recem-nascido", "gravidez",
        "pos-parto", "hipotireoidismo", "tireoide", "anemia", "apneia",
        "doenca", "dor cronica", "medicamento", "alcool", "drogas",
    ],
}

RISCO = {
    "alto": [
        "vou me matar", "vou me suicidar", "quero morrer", "nao quero mais viver",
        "planejei me matar", "ja tenho o metodo", "me despedir", "carta de despedida",
        "vou acabar com tudo", "nao vale a pena viver", "melhor morrer",
        "tomei todos os comprimidos", "me cortei",
    ],
    "moderado": [
        "as vezes penso em morrer", "penso em desaparecer", "vontade de sumir",
        "sem esperanca", "desesperanca", "nao vejo saida", "cansado de viver",
        "inutil", "peso para todos", "nao tenho motivo para viver",
    ],
    "baixo": [
        "sofrimento", "solidao", "sozinho", "sozinha", "chorando", "tristeza",
        "angustia", "medo", "inseguranca",
    ],
}

DEPENDENCIA = {
    "alcool": ["alcool", "bebida", "bebado", "bebada", "cerveja", "cachaca", "vinho", "embriaguez",
               "bebo", "beber", "bebendo", "bebi", "birita", "cana"],
    "drogas": ["droga", "drogas", "cocaina", "crack", "maconha", "morfina", "rebite", "entorpecente",
               "cheiro", "fumo", "baseado", "rebite"],
    "jogos": ["jogo", "jogos", "aposta", "apostas", "cassino", "bet", "betano", "roleta",
              "videogame", "game", "loot box", "free fire", "cs2", "aposto", "apostando", "vicio"],
    "medicamentos": ["rivotril", "clonazepam", "diazepam", "benzo", "remedio para dormir"],
}

DEPENDENCIA_CRITERIOS = [
    "perda de controle", "nao consigo parar", "abstinencia", "tolerancia",
    "deixei de fazer", "gastei tudo", "endividado", "menti", "escondi",
    "todo dia", "todos os dias", "aumentei a dose", "usei escondido",
    "nao consigo ficar sem", "abandonei", "perdi o controle",
]

STOPWORDS = set(
    """a o e de da do das dos em no na nos nas um uma uns umas que se por para com sem
    ao aos as os me te lhe nos vos lhes meu minha seu sua nosso nossa este esta esse essa
    isso isto aquilo eu tu ele ela nos eles elas voce voces ja nao sim mas ou como quando
    onde porque muito mais menos sobre entre ate depois antes durante sempre nunca tambem
    so bem mal ser estar ter fazer ir vir poder querer ficar dar ver ate mesmo ainda
    """.split()
)


def _achados(texto_norm: str, termos: list[str]) -> list[str]:
    return [t for t in termos if re.search(rf"(?<!\w){re.escape(t)}(?!\w)", texto_norm)]


def detectar_sinais(texto: str) -> dict:
    tn = normalizar(texto)
    return {dimensao: _achados(tn, termos) for dimensao, termos in SINAIS.items()}


def detectar_risco(texto: str) -> dict:
    tn = normalizar(texto)
    achados = {nivel: _achados(tn, termos) for nivel, termos in RISCO.items()}
    if achados["alto"]:
        nivel = "alto"
    elif achados["moderado"]:
        nivel = "moderado"
    elif achados["baixo"]:
        nivel = "baixo"
    else:
        nivel = "nenhum"
    return {"nivel": nivel, "termos": achados}


def detectar_dependencia(texto: str) -> dict:
    tn = normalizar(texto)
    substancias = {tipo: _achados(tn, termos) for tipo, termos in DEPENDENCIA.items()}
    criterios = _achados(tn, DEPENDENCIA_CRITERIOS)
    presentes = {k: v for k, v in substancias.items() if v}
    return {
        "substancias": presentes,
        "criterios": criterios,
        "flag": bool(presentes and criterios),
        "mencoes": [t for v in substancias.values() for t in v],
    }
