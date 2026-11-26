"""Leitores de perfis explícitos, com identificação da origem de cada registro."""

import csv
import hashlib
import io
import json
from decimal import Decimal
from pathlib import Path


PERFIS = {
    'tribunal': ('tribunal.csv', 'cp1252', ';', ['numero_processo', 'ente_devedor', 'valor_face']),
    'hub': ('hub.csv', 'utf-8', ',', ['processo', 'ente', 'valor_face', 'apresentado_em', 'prazo_pagamento']),
    'pagamentos': ('pagamentos.json', 'utf-8', None, None),
    'apresentacoes': ('apresentacoes.json', 'utf-8', None, None),
}


def _objeto(pares):
    resultado = {}
    for chave, valor in pares:
        if chave in resultado:
            raise ValueError(f'Chave JSON repetida: {chave}.')
        resultado[chave] = valor
    return resultado


def _constante(valor):
    raise ValueError(f'Constante JSON inválida: {valor}.')


def ler_entradas(pasta: Path) -> tuple[dict, dict]:
    entradas, hashes = {}, {}
    for fonte, (nome, encoding, separador, colunas) in PERFIS.items():
        raw = (pasta / nome).read_bytes()
        hashes[nome] = hashlib.sha256(raw).hexdigest()
        texto = raw.decode(encoding, errors='strict')
        registros = []
        if separador:
            leitor = csv.reader(io.StringIO(texto, newline=''), delimiter=separador, strict=True)
            if next(leitor, None) != colunas:
                raise ValueError(f'{nome}: cabeçalho incompatível com o perfil esperado.')
            while True:
                linha = leitor.line_num + 1
                try:
                    valores = next(leitor)
                except StopIteration:
                    break
                if not valores:
                    continue
                if len(valores) != len(colunas):
                    raise ValueError(f'{nome}:{linha}: quantidade de colunas inválida.')
                row = dict(zip(colunas, valores))
                registros.append({'origem': {'arquivo': nome, 'linha': linha, 'indice': len(registros)+1},
                                  'original': row})
        else:
            decoder = json.JSONDecoder(parse_float=Decimal, object_pairs_hook=_objeto, parse_constant=_constante)
            dados = decoder.decode(texto)
            if not isinstance(dados, list) or any(not isinstance(row, dict) for row in dados):
                raise ValueError(f'{nome}: esperado um array de objetos.')
            pos = texto.index('[') + 1
            for indice, row in enumerate(dados, 1):
                while texto[pos].isspace() or texto[pos] == ',':
                    pos += 1
                linha = texto.count('\n', 0, pos) + 1
                _, pos = decoder.raw_decode(texto, pos)
                registros.append({'origem': {'arquivo': nome, 'linha': linha, 'indice': indice}, 'original': row})
        entradas[fonte] = registros
    return entradas, hashes
