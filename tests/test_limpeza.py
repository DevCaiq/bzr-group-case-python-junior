import json
import shutil
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from precatorios import arquivos, limpeza

ROOT = Path(__file__).resolve().parents[1]


class LimpezaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dados = Path(self.temp.name) / 'dados'
        shutil.copytree(ROOT / 'dados', self.dados)

    def alterar_eventos(self, func):
        path = self.dados / 'pagamentos.json'
        eventos = json.loads(path.read_text(encoding='utf-8'))
        func(eventos)
        path.write_text(json.dumps(eventos), encoding='utf-8')

    def test_leitor_registra_origem_e_nao_perde_centavos(self):
        entradas, hashes = arquivos.ler_entradas(self.dados)
        self.assertEqual(len(hashes), 4)
        self.assertEqual(entradas['tribunal'][0]['original']['ente_devedor'], 'Município de São Paulo')
        self.assertEqual(entradas['pagamentos'][0]['original']['valor'], Decimal('15000.0'))
        self.assertEqual(entradas['pagamentos'][1]['origem'],
                         {'arquivo': 'pagamentos.json', 'linha': 10, 'indice': 2})

    def test_todos_eventos_sao_contabilizados_sem_somar_versoes(self):
        r = limpeza.limpar(self.dados)
        self.assertEqual(r['resumo']['eventos_recebidos'], 13)
        self.assertEqual(r['resumo']['eventos_aceitos'], 6)
        self.assertEqual(r['resumo']['eventos_pendentes'], 6)
        self.assertEqual(r['resumo']['duplicatas_descartadas'], 1)
        aceitos = {x['evento_id']: x for x in r['eventos_aceitos']}
        self.assertEqual(aceitos['ev-002']['valor'], '2500.50')
        self.assertEqual(aceitos['ev-002']['data_pagamento'], '2025-04-10')
        self.assertEqual(len(aceitos['ev-002']['origens']), 2)
        self.assertNotIn('ev-001', aceitos)
        self.assertNotIn('ev-007', aceitos)
        self.assertEqual(len(r['eventos_recebidos']), 13)
        self.assertTrue(all(x['motivos'] for x in r['eventos_recebidos'] if x['status']=='pendente'))

    def test_base_preserva_conflitos_cobertura_e_fuso_pendente(self):
        r = limpeza.limpar(self.dados)
        base = {x['processo']: x for x in r['base']}
        self.assertEqual(len(base), 6)
        self.assertEqual(base['00123451020198260053']['prazo_calculado'], '2026-12-31')
        self.assertIsNone(base['00234562120208260053']['valor_face'])
        self.assertIsNone(base['00456784320215020011']['ente_devedor'])
        self.assertIsNone(base['00567895420174036100']['prazo_calculado'])
        self.assertIn('cobertura_divergente', base['00678906520168260053']['pendencias'])
        self.assertTrue(all(x['saldo_definitivo'] is None for x in base.values()))
        self.assertEqual(base['00123451020198260053']['subtotal_pagamentos_aceitos'], '2500.50')
        self.assertEqual(sum(Decimal(x['subtotal_pagamentos_aceitos']) for x in base.values()), Decimal('23700.50'))

    def test_versao_invalida_bloqueia_todo_o_evento(self):
        self.alterar_eventos(lambda e: e.append(dict(e[2], valor=None)))
        r = limpeza.limpar(self.dados)
        self.assertNotIn('ev-003', [x['evento_id'] for x in r['eventos_aceitos']])
        self.assertEqual(len([x for x in r['eventos_recebidos'] if x['original']['evento_id']=='ev-003' and x['status']=='pendente']), 2)

    def test_evento_sem_cadastro_nao_e_importado(self):
        self.alterar_eventos(lambda e: e.append(dict(e[2], evento_id='novo', processo='99999999999999999999')))
        r = limpeza.limpar(self.dados)
        self.assertNotIn('novo', [x['evento_id'] for x in r['eventos_aceitos']])
        self.assertTrue(any(x['codigo']=='processo_sem_cadastro' for x in r['ocorrencias']))

    def test_cadastro_repetido_nao_sobrescreve_valor(self):
        p = self.dados / 'hub.csv'
        with p.open('a', encoding='utf-8') as stream:
            stream.write('\n0012345-10.2019.8.26.0053,MUNICIPIO DE SAO PAULO,46000.00,2025-04-02,2026-12-31\n')
        r = limpeza.limpar(self.dados)
        row = next(x for x in r['base'] if x['processo']=='00123451020198260053')
        self.assertEqual(len(row['fontes']['hub']), 2)
        self.assertIsNone(row['valor_face'])
        self.assertIn('cadastro_repetido', row['pendencias'])

    def test_falhas_estruturais_interrompem_sem_base_parcial(self):
        path = self.dados / 'pagamentos.json'
        for texto in ['{', '{}', '[null]', '[{"evento_id":"a","evento_id":"b"}]', '[NaN]']:
            with self.subTest(texto=texto):
                path.write_text(texto, encoding='utf-8')
                with self.assertRaises(ValueError):
                    limpeza.limpar(self.dados)

    def test_csv_com_coluna_ausente_nao_desloca_dados(self):
        (self.dados / 'tribunal.csv').write_text('numero_processo;ente_devedor\n123;abc', encoding='cp1252')
        with self.assertRaises(ValueError):
            limpeza.limpar(self.dados)

    def test_origem_csv_apos_linha_vazia_e_campo_multilinha(self):
        (self.dados / 'tribunal.csv').write_text(
            'numero_processo;ente_devedor;valor_face\n\n'
            '0012345-10.2019.8.26.0053;"Município de\nSão Paulo";45.000,00\n'
            '0023456-21.2020.8.26.0053;Estado;30.000,00\n', encoding='cp1252')
        entradas, _ = arquivos.ler_entradas(self.dados)
        self.assertEqual([r['origem']['linha'] for r in entradas['tribunal']], [3, 5])
