import unittest
from decimal import Decimal

from precatorios import regras


class RegrasTests(unittest.TestCase):
    def test_dinheiro_preserva_centavos_sem_float(self):
        for entrada, esperado in [('2.500,50', '2500.50'), ('45000.00', '45000.00'),
                                  (Decimal('0.10'), '0.10'), (8000, '8000.00')]:
            with self.subTest(entrada=entrada):
                self.assertEqual(regras.dinheiro(entrada), Decimal(esperado))

    def test_dinheiro_rejeita_valores_ambiguos_ou_invalidos(self):
        for entrada in [None, True, 0, -200, 1.5, 'NaN', 'Infinity', '1.001',
                        '1,234.56', '1e3', '2.50,00', '', ' 1.00']:
            with self.subTest(entrada=entrada), self.assertRaises(ValueError):
                regras.dinheiro(entrada)

    def test_processo_preserva_zeros_e_aceita_apenas_formatos_conhecidos(self):
        self.assertEqual(regras.processo('0012345-10.2019.8.26.0053'), '00123451020198260053')
        self.assertEqual(regras.processo('00234562120208260053'), '00234562120208260053')
        for entrada in ['', None, 123, 'x00123451020198260053', '12345-10.2019.8.26.0053']:
            with self.subTest(entrada=entrada), self.assertRaises(ValueError):
                regras.processo(entrada)

    def test_data_brasileira_nao_troca_mes_e_dia(self):
        self.assertEqual(regras.data_pagamento('10/04/2025'), '2025-04-10')
        self.assertEqual(regras.data_pagamento('2024-02-29'), '2024-02-29')
        for entrada in ['2025-02-29', '2025-4-2', '2025-04-02T10:00:00', None]:
            with self.subTest(entrada=entrada), self.assertRaises(ValueError):
                regras.data_pagamento(entrada)

    def test_prazo_corte_inclusivo_e_ano_bissexto(self):
        for entrada, esperado in [('2025-04-01', '2026-12-31'), ('2025-04-02', '2026-12-31'),
                                  ('2025-04-03', '2027-12-31'), ('2024-02-29', '2025-12-31'),
                                  ('2023-12-31', '2025-12-31')]:
            with self.subTest(entrada=entrada):
                self.assertEqual(regras.prazo(entrada), esperado)

    def test_prazo_nao_inventa_fuso(self):
        for entrada in ['2025-04-03T01:00:00Z', '2025-04-02T23:30:00-03:00']:
            with self.subTest(entrada=entrada), self.assertRaises(ValueError):
                regras.prazo(entrada)
