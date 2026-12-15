"""Linha de comando do perAI."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import config, instrumentos
from .agentes import Orquestrador
from .knowledge import BaseConhecimento, carregar_kb
from .nn import ModeloTriagem
from .storage import criar_armazenamento


def _orquestrador() -> Orquestrador:
    if not config.MODELO_PATH.exists():
        raise SystemExit("Modelo ausente. Rode: python scripts/build_kb.py && python scripts/train_model.py")
    modelo = ModeloTriagem.carregar(config.MODELO_PATH)
    kb = BaseConhecimento(carregar_kb())
    return Orquestrador(modelo, kb, criar_armazenamento())


def cmd_triagem(args: argparse.Namespace) -> int:
    orq = _orquestrador()
    if args.saida:
        args.relatorio = True
    caso = orq.abrir_caso(
        args.texto,
        consentimento=args.consentimento,
        codigo_paciente=args.paciente,
        codigo_psicologo=args.psicologo,
    )
    if args.json:
        print(json.dumps(caso, ensure_ascii=False, indent=2))
    else:
        t = caso["triagem"]
        print(f"Caso: {caso['id']}")
        print(f"Paciente: {caso['codigo_paciente']} | Psicologo: {caso['codigo_psicologo']}")
        print(f"Decisao: {t['decisao']} | suspeita: {t['suspeita_burnout']} | score: {t['score_composto']}")
        print(f"Risco: {t['risco']['nivel']} | dependencia: {t['dependencia']['flag']}")
        print(f"Proximo passo: {t['proximo_passo']}")
        if t.get("encaminhamento_psiquiatrico"):
            print(f"Encaminhamento psiquiatrico: {t['encaminhamento_psiquiatrico']}")
        if t["instrumentos_sugeridos"]:
            print("Instrumentos:", ", ".join(i["id"] for i in t["instrumentos_sugeridos"]))
        if caso.get("convite", {}).get("token"):
            print(f"Link do paciente: /teste/{caso['convite']['token']} (validade {config.CONVITE_TTL_DIAS} dias)")
        for alerta in t["alertas"]:
            print("Alerta:", alerta)
        for diferencial in t["diferenciais_considerados"]:
            print(f"Diferencial: {diferencial['condicao']} (n={diferencial['n']})")
        if orq.storage.modo == "memoria" and not args.relatorio:
            print(
                "Modo sem retencao: o caso existe apenas nesta execucao e nao foi gravado em disco. "
                "Use --relatorio para emitir o relatorio na mesma chamada."
            )
    if args.relatorio:
        try:
            caso = orq.gerar_relatorio(caso["id"])
        except ValueError as exc:
            print(f"\n{exc}")
            return 0
        markdown = caso["relatorio"]["markdown"]
        print("\n" + markdown)
        if args.saida:
            destino = Path(args.saida)
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(markdown, encoding="utf-8")
            print(f"\nRelatorio salvo em {destino.resolve()}")
    return 0


def cmd_relatorio(args: argparse.Namespace) -> int:
    orq = _orquestrador()
    try:
        caso = orq.gerar_relatorio(args.caso_id)
    except KeyError:
        if orq.storage.modo == "memoria":
            print(
                "Caso nao encontrado: no modo sem retencao os casos nao persistem entre execucoes. "
                "Gere o relatorio na mesma chamada (perai triagem --relatorio ...)."
            )
            return 2
        raise
    if args.md or args.saida:
        conteudo = caso["relatorio"]["markdown"]
    else:
        conteudo = json.dumps(caso["relatorio"]["json"], ensure_ascii=False, indent=2)
    if args.saida:
        destino = Path(args.saida)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(conteudo, encoding="utf-8")
        print(f"Relatorio salvo em {destino.resolve()}")
    else:
        print(conteudo)
    return 0


def cmd_listar(args: argparse.Namespace) -> int:
    orq = _orquestrador()
    for caso in orq.storage.listar(limite=args.limite):
        print(f"{caso['id']} | {caso['etapa']} | {caso['decisao']} | {caso['criado_em']}")
    return 0


def cmd_instrumentos(_: argparse.Namespace) -> int:
    print(json.dumps(instrumentos.listar(), ensure_ascii=False, indent=2))
    return 0


def cmd_servir(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("perai.api:app", host=args.host, port=args.porta, reload=args.reload)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="perai", description="perAI - triagem assistida de burnout")
    sub = parser.add_subparsers(dest="comando", required=True)

    triagem = sub.add_parser("triagem", help="Analisa 1 a 3 relatos")
    triagem.add_argument("--paciente", required=True, help="Codigo pseudonimo do paciente")
    triagem.add_argument("--psicologo", required=True, help="Codigo pseudonimo do psicologo")
    triagem.add_argument("--texto", action="append", required=True, help="Relato (repita ate 3 vezes)")
    triagem.add_argument("--consentimento", action="store_true", help="Declara consentimento registrado")
    triagem.add_argument("--json", action="store_true")
    triagem.add_argument("--relatorio", action="store_true", help="Gera o relatorio parcial na mesma execucao")
    triagem.add_argument("--saida", help="Salva o relatorio Markdown no caminho indicado (implica --relatorio)")
    triagem.set_defaults(func=cmd_triagem)

    relatorio = sub.add_parser("relatorio", help="Gera o relatorio parcial de um caso")
    relatorio.add_argument("caso_id")
    relatorio.add_argument("--md", action="store_true")
    relatorio.add_argument("--saida", help="Salva o relatorio no caminho indicado (Markdown com --md, senao JSON)")
    relatorio.set_defaults(func=cmd_relatorio)

    listar = sub.add_parser("casos", help="Lista casos armazenados")
    listar.add_argument("--limite", type=int, default=20)
    listar.set_defaults(func=cmd_listar)

    inst = sub.add_parser("instrumentos", help="Lista instrumentos do acervo")
    inst.set_defaults(func=cmd_instrumentos)

    servir = sub.add_parser("servir", help="Sobe a API HTTP")
    servir.add_argument("--host", default="127.0.0.1")
    servir.add_argument("--porta", type=int, default=8090)
    servir.add_argument("--reload", action="store_true")
    servir.set_defaults(func=cmd_servir)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
