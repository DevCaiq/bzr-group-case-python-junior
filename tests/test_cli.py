import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from precatorios import __main__ as interface

ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.pasta = Path(self.temp.name)
        self.dados = self.pasta / 'dados'
        self.saida = self.pasta / 'saidas'
        shutil.copytree(ROOT / 'dados', self.dados)

    def rodar(self, saida=None):
        return subprocess.run([sys.executable, '-m', 'precatorios', '--entrada', str(self.dados),
                               '--saida', str(saida or self.saida)], cwd=ROOT, capture_output=True, text=True)

    def test_execucao_repetida_identica_e_originais_preservados(self):
        antes = {p.name: p.read_bytes() for p in self.dados.iterdir()}
        primeira = self.rodar()
        self.assertEqual(primeira.returncode, 2, primeira.stderr)
        primeira_saida = {p.name:p.read_bytes() for p in self.saida.iterdir()}
        self.assertEqual(set(primeira_saida), {'resultado.json', 'relatorio.md'})
        segunda = self.rodar()
        self.assertEqual(segunda.returncode, 2, segunda.stderr)
        self.assertEqual(primeira_saida, {p.name:p.read_bytes() for p in self.saida.iterdir()})
        self.assertEqual(antes, {p.name:p.read_bytes() for p in self.dados.iterdir()})
        resultado = json.loads(primeira_saida['resultado.json'])
        for nome, esperado in resultado['entradas_sha256'].items():
            self.assertEqual(hashlib.sha256(antes[nome]).hexdigest(), esperado)
        self.assertEqual(resultado['resumo']['eventos_aceitos'], 6)
        self.assertIn(b'ev-001', primeira_saida['relatorio.md'])

    def test_saida_sobreposta_a_entrada_e_bloqueada(self):
        for saida in [self.dados, self.dados / 'saida', self.pasta]:
            with self.subTest(saida=saida):
                r = self.rodar(saida)
                self.assertEqual(r.returncode, 1, r.stderr)
                self.assertFalse((saida / 'resultado.json').exists())

    def test_arquivo_ausente_nao_publica_resultado(self):
        (self.dados / 'pagamentos.json').unlink()
        r = self.rodar()
        self.assertEqual(r.returncode, 1)
        self.assertFalse(self.saida.exists())
        self.assertNotIn('Traceback', r.stderr)

    def test_json_invalido_nao_sobrescreve_execucao_anterior(self):
        self.assertEqual(self.rodar().returncode, 2)
        anterior = (self.saida / 'resultado.json').read_bytes()
        (self.dados / 'pagamentos.json').write_text('{', encoding='utf-8')
        self.assertEqual(self.rodar().returncode, 1)
        self.assertEqual((self.saida / 'resultado.json').read_bytes(), anterior)

    def test_lote_vazio_valido_conclui_sem_pendencias(self):
        for nome in ['pagamentos.json', 'apresentacoes.json']:
            (self.dados / nome).write_text('[]', encoding='utf-8')
        for nome, encoding in [('hub.csv','utf-8'), ('tribunal.csv','cp1252')]:
            p = self.dados / nome
            cabecalho = p.read_text(encoding=encoding).splitlines()[0]
            p.write_text(cabecalho+'\n', encoding=encoding)
        r = self.rodar()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads((self.saida / 'resultado.json').read_text(encoding='utf-8'))['resumo']['processos'], 0)

    def test_entrada_linkada_a_arquivo_de_saida_nao_e_sobrescrita(self):
        self.saida.mkdir()
        fonte = self.dados / 'pagamentos.json'
        destino = self.saida / 'resultado.json'
        original = fonte.read_bytes()
        destino.write_bytes(original)
        fonte.unlink()
        try:
            fonte.symlink_to(destino)
        except (OSError, NotImplementedError):
            self.skipTest('Criação de links simbólicos indisponível neste ambiente.')
        r = self.rodar()
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(destino.read_bytes(), original)

    def test_destinos_resolvidos_iguais_sao_bloqueados(self):
        arquivo = self.pasta / 'resultado.json'
        with self.assertRaises(ValueError):
            interface.validar_destinos([arquivo], [self.dados / '..' / 'resultado.json'])
        interface.validar_destinos([self.dados / 'pagamentos.json'], [arquivo])
