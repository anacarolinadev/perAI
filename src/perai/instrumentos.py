"""Bancos de itens e apuracao dos instrumentos do acervo.

Fontes:
- BAT versao brasileira (BAT-Brazil-3.pdf; Schaufeli, De Witte & Desart, 2019)
- CBI-Br (Copenhagen_Burnout_Inventory_-_Vers_o_brasileira-1.pdf; Rocha et al., 2020)
- ECB (Tamayo & Troccoli, 2009) - apenas ficha tecnica; itens nao constam no PDF.

IMPORTANTE: o BAT e o CBI-Br nao possuem pontos de corte clinicos validados na
versao brasileira. As faixas abaixo sao DESCRITIVAS e servem apenas para
comunicacao dos escores; a interpretacao final e clinica.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import config

ESCALA_BAT = {
    1: "Nunca",
    2: "Raramente",
    3: "Algumas vezes",
    4: "Com frequencia",
    5: "Sempre",
}

ESCALA_CBI = {
    0: "Nunca / em grau muito baixo",
    25: "Raramente / em grau baixo",
    50: "As vezes / em certo grau",
    75: "Frequentemente / em grau elevado",
    100: "Sempre / em grau muito elevado",
}


@dataclass
class Item:
    numero: int
    texto: str
    dimensao: str
    reduzida: bool = False


@dataclass
class Instrumento:
    id: str
    nome: str
    versao: str
    fonte: str
    itens: list[Item] = field(default_factory=list)
    escala: dict = field(default_factory=dict)
    subescalas: dict = field(default_factory=dict)
    secundarias: list[Item] = field(default_factory=list)
    observacoes: list[str] = field(default_factory=list)

    def para_dict(self) -> dict:
        return {
            "id": self.id,
            "nome": self.nome,
            "versao": self.versao,
            "fonte": self.fonte,
            "escala": {str(k): v for k, v in self.escala.items()},
            "subescalas": self.subescalas,
            "itens": [i.__dict__ for i in self.itens],
            "secundarias": [i.__dict__ for i in self.secundarias],
            "observacoes": self.observacoes,
        }


def _bat() -> Instrumento:
    itens = [
        Item(1, "No trabalho, sinto-me mentalmente exausto", "exaustao", True),
        Item(2, "Tudo o que faco no trabalho exige muito esforco", "exaustao"),
        Item(3, "Acho dificil recuperar minha energia depois de um dia de trabalho", "exaustao", True),
        Item(4, "No trabalho, sinto-me fisicamente exausto", "exaustao", True),
        Item(5, "Ao levantar pela manha, me falta energia para comecar um novo dia no trabalho", "exaustao"),
        Item(6, "Quero ser ativo no trabalho, mas de alguma forma nao consigo", "exaustao"),
        Item(7, "Quando eu me esforco no trabalho, me canso mais rapido do que o normal", "exaustao"),
        Item(8, "No final do meu dia de trabalho, eu me sinto mentalmente exausto e esgotado", "exaustao"),
        Item(9, "Eu luto para encontrar algum entusiasmo pelo meu trabalho", "distanciamento_mental", True),
        Item(10, "Nao penso no que estou fazendo no meu trabalho, eu funciono em piloto automatico", "distanciamento_mental"),
        Item(11, "Sinto forte aversao pelo meu trabalho", "distanciamento_mental", True),
        Item(12, "Sinto-me indiferente em relacao ao meu trabalho", "distanciamento_mental"),
        Item(13, "Sou pessimista sobre o que meu trabalho significa para os outros", "distanciamento_mental", True),
        Item(14, "Em meu trabalho, tenho dificuldade em manter o foco", "declinio_cognitivo", True),
        Item(15, "No trabalho, eu me esforco para pensar claramente", "declinio_cognitivo"),
        Item(16, "Sou esquecido e distraido no trabalho", "declinio_cognitivo"),
        Item(17, "Tenho dificuldade em me concentrar quando estou trabalhando", "declinio_cognitivo", True),
        Item(18, "Cometo erros no trabalho porque minha mente esta em outras coisas", "declinio_cognitivo", True),
        Item(19, "No trabalho, sinto-me incapaz de controlar as minhas emocoes", "declinio_emocional", True),
        Item(20, "Eu nao me reconheco na maneira como reajo emocionalmente no trabalho", "declinio_emocional", True),
        Item(21, "Durante o trabalho, fico irritado quando as coisas nao sao do jeito que eu quero", "declinio_emocional"),
        Item(22, "Fico insatisfeito e triste no trabalho sem saber o porque", "declinio_emocional"),
        Item(23, "No trabalho, eu posso ter reacoes exageradas sem querer", "declinio_emocional", True),
    ]
    secundarias = [
        Item(1, "Tenho dificuldades em adormecer ou ficar dormindo", "queixas_psicologicas"),
        Item(2, "Tendo a ser preocupado", "queixas_psicologicas"),
        Item(3, "Sinto-me tenso e estressado", "queixas_psicologicas"),
        Item(4, "Sinto-me ansioso e/ou sofro de ataques de panico", "queixas_psicologicas"),
        Item(5, "Barulho e multidoes me perturbam", "queixas_psicologicas"),
        Item(6, "Sofro de palpitacoes ou dores no peito", "queixas_psicossomaticas"),
        Item(7, "Sofro de dores no estomago e/ou intestinais", "queixas_psicossomaticas"),
        Item(8, "Sofro de dores de cabeca", "queixas_psicossomaticas"),
        Item(9, "Sofro de dores musculares, como no pescoco, ombros ou costas", "queixas_psicossomaticas"),
        Item(10, "Fico doente muitas vezes", "queixas_psicossomaticas"),
    ]
    subescalas = {
        "exaustao": {"itens": list(range(1, 9)), "rotulo": "Exaustao"},
        "distanciamento_mental": {"itens": list(range(9, 14)), "rotulo": "Distanciamento mental"},
        "declinio_cognitivo": {"itens": list(range(14, 19)), "rotulo": "Declinio no controle cognitivo"},
        "declinio_emocional": {"itens": list(range(19, 24)), "rotulo": "Declinio no controle emocional"},
    }
    obs = [
        "Versao brasileira para o trabalho (23 itens primarios) e BAT-geral.",
        "Itens marcados (*) compoem a versao reduzida (12 itens).",
        "Nao ha pontos de corte clinicos validados para o BAT (Schaufeli et al., 2020).",
        "Escala de frequencia de 1 (Nunca) a 5 (Sempre); escore = media dos itens.",
    ]
    return Instrumento(
        id="bat",
        nome="Burnout Assessment Tool",
        versao="BAT - versao brasileira para o trabalho",
        fonte="artigos/BAT-Brazil-3.pdf; Schaufeli, De Witte & Desart (2019/2020)",
        itens=itens,
        escala=ESCALA_BAT,
        subescalas=subescalas,
        secundarias=secundarias,
        observacoes=obs,
    )


CBI_ITENS = [
    (1, "Com que frequencia voce se sente cansado(a)?", "burnout_pessoal"),
    (2, "Com que frequencia se sente fisicamente exausto(a)?", "burnout_pessoal"),
    (3, "Com que frequencia se sente emocionalmente exausto(a)?", "burnout_pessoal"),
    (4, "Com que frequencia voce pensa: 'Eu nao aguento mais'?", "burnout_pessoal"),
    (5, "Com que frequencia se sente esgotado(a)?", "burnout_pessoal"),
    (6, "Com que frequencia se sente fraco(a) e suscetivel de adoecer?", "burnout_pessoal"),
    (7, "Sente-se esgotado(a) no final de um dia de trabalho?", "burnout_trabalho"),
    (8, "Sente-se exausto(a) logo pela manha quando pensa em mais um dia de trabalho?", "burnout_trabalho"),
    (9, "Sente que cada hora de trabalho e cansativa para voce?", "burnout_trabalho"),
    (10, "O seu trabalho e emocionalmente exaustivo?", "burnout_trabalho"),
    (11, "Sente-se frustrado com o seu trabalho?", "burnout_trabalho"),
    (12, "Sente-se exausto de forma prolongada com o seu trabalho?", "burnout_trabalho"),
    (13, "Voce acha dificil trabalhar com seus colegas?", "burnout_colegas"),
    (14, "Sente que esgota sua energia quando trabalha com colegas?", "burnout_colegas"),
    (15, "Acha frustrante trabalhar com colegas?", "burnout_colegas"),
    (16, "Sente que da mais do que recebe quando trabalha com colegas?", "burnout_colegas"),
    (17, "Esta cansado de aturar os colegas?", "burnout_colegas"),
    (18, "Alguma vez se questiona quanto tempo mais conseguira trabalhar com os colegas?", "burnout_colegas"),
]


def _cbi() -> Instrumento:
    itens = [Item(n, t, d) for n, t, d in CBI_ITENS]
    subescalas = {
        "burnout_pessoal": {"itens": list(range(1, 7)), "rotulo": "Burnout pessoal (PB)"},
        "burnout_trabalho": {"itens": list(range(7, 13)), "rotulo": "Burnout relacionado ao trabalho (WB)"},
        "burnout_colegas": {"itens": list(range(13, 19)), "rotulo": "Burnout relacionado a colegas/clientes (CB)"},
    }
    obs = [
        "CBI-Br com 18 itens no formulario do acervo; o manual declara 19 itens e CB nos itens 14-18.",
        "Divergencia registrada: adotamos 13-18 como CB conforme o formulario aplicado.",
        "Sem pontos de corte clinicos brasileiros (Rocha et al., 2020); faixas descritivas.",
        "Escore por subescala: media dos itens convertida para 0-100 (Nunca=0 ... Sempre=100).",
    ]
    return Instrumento(
        id="cbi",
        nome="Copenhagen Burnout Inventory - versao brasileira",
        versao="CBI-Br",
        fonte="artigos/Copenhagen_Burnout_Inventory_-_Vers_o_brasileira-1.pdf; Rocha et al. (2020)",
        itens=itens,
        escala=ESCALA_CBI,
        subescalas=subescalas,
        observacoes=obs,
    )


def _ecb() -> Instrumento:
    return Instrumento(
        id="ecb",
        nome="Escala de Caracterizacao do Burnout",
        versao="ECB (35 itens)",
        fonte="artigos/ECB.pdf; Tamayo & Troccoli (2009)",
        itens=[],
        escala={},
        subescalas={
            "exaustao_emocional": {"itens": [], "rotulo": "Exaustao emocional (alfa=0,93)"},
            "desumanizacao": {"itens": [], "rotulo": "Desumanizacao (alfa=0,84)"},
            "decepcao_trabalho": {"itens": [], "rotulo": "Decepcao no trabalho (alfa=0,90)"},
        },
        observacoes=[
            "Itens nao constam no PDF do acervo (tabela em imagem); apuracao indisponivel no MVP.",
            "Instrumento citado como alternativa historica em portugues, com 3 fatores.",
        ],
    )


INSTRUMENTOS = {i.id: i for i in (_bat(), _cbi(), _ecb())}


def listar() -> list[dict]:
    return [
        {
            "id": i.id,
            "nome": i.nome,
            "versao": i.versao,
            "n_itens": len(i.itens),
            "subescalas": {k: v["rotulo"] for k, v in i.subescalas.items()},
            "observacoes": i.observacoes,
        }
        for i in INSTRUMENTOS.values()
    ]


def selecionar(contexto: dict) -> list[dict]:
    """Escolhe instrumentos conforme o contexto do caso (com justificativa)."""
    sinais = contexto.get("sinais", {})
    escolhas: list[dict] = []
    trabalho = bool(sinais.get("trabalho"))
    interpessoal = any(
        t in " ".join(sinais.get("trabalho", [])).lower()
        for t in ("colegas", "cliente", "paciente", "aluno", "atendimento", "equipe")
    )
    exaustao = bool(sinais.get("exaustao"))
    cognitivo = bool(sinais.get("cognitivo"))
    emocional = bool(sinais.get("emocional"))

    if trabalho or exaustao or cognitivo or emocional:
        escolhas.append(
            {
                "id": "bat",
                "versao": "BAT - versao brasileira para o trabalho",
                "justificativa": (
                    "Relato com conteudo ocupacional; o BAT cobre exaustao, distanciamento "
                    "mental, declinio cognitivo e emocional, dimensoes alinhadas ao CID-11."
                ),
                "prioridade": "principal",
            }
        )
        if interpessoal:
            escolhas.append(
                {
                    "id": "cbi",
                    "versao": "CBI-Br",
                    "justificativa": (
                        "Presenca de desgaste interpessoal no trabalho (colegas/clientes); "
                        "o CBI-Br detalha burnout pessoal, do trabalho e com colegas."
                    ),
                    "prioridade": "complementar",
                }
            )
    if not trabalho:
        escolhas.append(
            {
                "id": "bat",
                "versao": "BAT-geral",
                "justificativa": (
                    "Sem vinculo ocupacional claro no relato; a versao geral evita atribuir "
                    "ao trabalho sintomas que podem ter outra origem."
                ),
                "prioridade": "principal",
            }
        )
    if not escolhas:
        escolhas.append(
            {
                "id": "cbi",
                "versao": "CBI-Br",
                "justificativa": "Relato predominantemente de exaustao; CBI-Br e breve e focado em exaustao.",
                "prioridade": "principal",
            }
        )
    unicos = []
    vistos = set()
    for escolha in escolhas:
        chave = (escolha["id"], escolha["versao"])
        if chave not in vistos:
            vistos.add(chave)
            unicos.append(escolha)
    return unicos


def _media(itens: list[Item], respostas: dict[int, float], conversao=None) -> float | None:
    valores = []
    for item in itens:
        if item.numero in respostas:
            valor = respostas[item.numero]
            valores.append(conversao(valor) if conversao else valor)
    if not valores:
        return None
    return sum(valores) / len(valores)


def _faixa_bat(media: float) -> str:
    if media < 2.0:
        return "baixo"
    if media < 3.0:
        return "moderado"
    if media < 4.0:
        return "elevado"
    return "muito elevado"


def _faixa_cbi(media: float) -> str:
    if media < 25:
        return "baixo"
    if media < 50:
        return "moderado"
    if media < 75:
        return "elevado"
    return "muito elevado"


def aplicar(
    instrumento_id: str,
    respostas: dict[int, float],
    respostas_secundarias: dict[int, float] | None = None,
    reduzida: bool = False,
) -> dict:
    instru = INSTRUMENTOS.get(instrumento_id)
    if instru is None:
        raise KeyError(f"Instrumento desconhecido: {instrumento_id}")
    if not instru.itens:
        raise ValueError(f"{instru.nome} sem itens disponiveis no acervo.")
    respostas = {int(k): float(v) for k, v in respostas.items()}

    if instrumento_id == "bat":
        validos = {k: v for k, v in respostas.items() if 1 <= v <= 5}
        necessarios = {i.numero for i in instru.itens if (not reduzida or i.reduzida)}
        if necessarios - set(validos):
            faltando = sorted(necessarios - set(validos))
            raise ValueError(f"Respostas ausentes ou invalidas para BAT: {faltando}")
        itens_usados = [i for i in instru.itens if (not reduzida or i.reduzida)]
        subescalas = {}
        for chave, meta in instru.subescalas.items():
            itens = [i for i in itens_usados if i.dimensao == chave]
            media = _media(itens, validos)
            subescalas[chave] = {
                "rotulo": meta["rotulo"],
                "n_itens": len(itens),
                "media": round(media, 2) if media is not None else None,
                "faixa": _faixa_bat(media) if media is not None else None,
                "percentual": round(media / 5 * 100, 1) if media is not None else None,
            }
        total = _media(itens_usados, validos)
        sec_validas = {int(k): float(v) for k, v in (respostas_secundarias or {}).items()}
        sec_validas = {k: v for k, v in sec_validas.items() if 1 <= v <= 5}
        secundarias = _media(instru.secundarias, sec_validas) if sec_validas else None
        resultado = {
            "instrumento": instru.id,
            "nome": instru.nome,
            "versao": instru.versao,
            "modo": "reduzida (12 itens)" if reduzida else "completa (23 itens)",
            "escalas": subescalas,
            "total_media": round(total, 2) if total is not None else None,
            "total_faixa": _faixa_bat(total) if total is not None else None,
            "secundarias_media": round(secundarias, 2) if secundarias is not None else None,
            "faixas_descritivas": True,
            "cautela": (
                "BAT nao possui pontos de corte clinicos validados; faixas sao descritivas "
                "(Schaufeli et al., 2020)."
            ),
            "fonte": instru.fonte,
        }
        return resultado

    if instrumento_id == "cbi":
        validos = {k: v for k, v in respostas.items() if v in (0, 25, 50, 75, 100)}
        if len(validos) < len(instru.itens):
            faltando = sorted({i.numero for i in instru.itens} - set(validos))
            raise ValueError(f"Respostas ausentes ou invalidas para CBI-Br: {faltando}")
        subescalas = {}
        for chave, meta in instru.subescalas.items():
            itens = [i for i in instru.itens if i.dimensao == chave]
            media = _media(itens, validos)
            subescalas[chave] = {
                "rotulo": meta["rotulo"],
                "n_itens": len(itens),
                "media": round(media, 2) if media is not None else None,
                "faixa": _faixa_cbi(media) if media is not None else None,
            }
        return {
            "instrumento": instru.id,
            "nome": instru.nome,
            "versao": instru.versao,
            "escalas": subescalas,
            "faixas_descritivas": True,
            "cautela": (
                "CBI-Br sem pontos de corte clinicos brasileiros (Rocha et al., 2020); "
                "faixas descritivas inspiradas em estudos internacionais."
            ),
            "fonte": instru.fonte,
        }

    raise ValueError(f"Apuracao de {instrumento_id} nao implementada no MVP.")
