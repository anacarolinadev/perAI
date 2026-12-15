from __future__ import annotations

import json
import unittest
from tempfile import TemporaryDirectory

from perai import config
from perai.storage import (
    Armazenamento,
    ArmazenamentoMemoria,
    criar_armazenamento,
    hash_texto,
    versionar_dados,
)


class TestArmazenamento(unittest.TestCase):
    def test_salvar_carregar_e_auditar(self) -> None:
        with TemporaryDirectory() as tmp:
            storage = Armazenamento(tmp, f"{tmp}/auditoria.jsonl")
            storage.salvar({"id": "caso-teste", "etapa": "triagem"})
            caso = storage.carregar("caso-teste")
            self.assertIsNotNone(caso)
            self.assertEqual(caso["etapa"], "triagem")
            self.assertIn("atualizado_em", caso)
            with open(f"{tmp}/auditoria.jsonl", encoding="utf-8") as fh:
                registros = [json.loads(linha) for linha in fh.read().splitlines()]
            self.assertEqual(registros[0]["evento"], "caso_salvo")

    def test_listar(self) -> None:
        with TemporaryDirectory() as tmp:
            storage = Armazenamento(tmp, f"{tmp}/auditoria.jsonl")
            for i in range(3):
                storage.salvar({"id": f"caso-{i}", "etapa": "triagem", "triagem": {"decisao": "x"}})
            self.assertEqual(len(storage.listar()), 3)

    def test_hash_e_versionamento(self) -> None:
        with TemporaryDirectory() as tmp:
            arquivo = f"{tmp}/dados.csv"
            with open(arquivo, "w", encoding="utf-8") as fh:
                fh.write("a,b\n1,2\n")
            self.assertEqual(hash_texto("abc"), hash_texto("abc"))
            manifesto = versionar_dados([__import__("pathlib").Path(arquivo)])
            self.assertEqual(len(manifesto["arquivos"]), 1)
            self.assertEqual(len(manifesto["arquivos"][0]["sha256"]), 64)


class TestArmazenamentoMemoria(unittest.TestCase):
    def test_nao_grava_em_disco(self) -> None:
        with TemporaryDirectory() as tmp:
            storage = ArmazenamentoMemoria()
            storage.salvar({"id": "caso-mem", "etapa": "triagem"})
            self.assertEqual(storage.modo, "memoria")
            self.assertIsNotNone(storage.carregar("caso-mem"))
            self.assertEqual(storage.total(), 1)
            self.assertEqual(list(__import__("pathlib").Path(tmp).iterdir()), [])

    def test_remover(self) -> None:
        storage = ArmazenamentoMemoria()
        storage.salvar({"id": "caso-x", "etapa": "triagem"})
        self.assertTrue(storage.remover("caso-x"))
        self.assertIsNone(storage.carregar("caso-x"))
        self.assertFalse(storage.remover("caso-x"))
        self.assertEqual(storage.auditoria()[-1]["evento"], "caso_removido")

    def test_isolamento_por_copia(self) -> None:
        storage = ArmazenamentoMemoria()
        caso = {"id": "caso-y", "etapa": "triagem"}
        storage.salvar(caso)
        caso["etapa"] = "alterado"
        self.assertEqual(storage.carregar("caso-y")["etapa"], "triagem")


class TestFabrica(unittest.TestCase):
    def test_criar_por_parametro_e_flag(self) -> None:
        from pathlib import Path

        self.assertEqual(criar_armazenamento(False).modo, "memoria")
        antigos = (config.CASOS_DIR, config.AUDITORIA)
        anterior_flag = config.PERSISTIR
        with TemporaryDirectory() as tmp:
            config.CASOS_DIR = Path(tmp) / "casos"
            config.AUDITORIA = Path(tmp) / "casos" / "auditoria.jsonl"
            try:
                self.assertEqual(criar_armazenamento(True).modo, "disco")
                config.PERSISTIR = False
                self.assertEqual(criar_armazenamento().modo, "memoria")
            finally:
                config.CASOS_DIR, config.AUDITORIA = antigos
                config.PERSISTIR = anterior_flag


if __name__ == "__main__":
    unittest.main()
