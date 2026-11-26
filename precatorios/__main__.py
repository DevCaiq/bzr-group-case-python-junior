"""Interface local: python -m precatorios --entrada dados --saida saidas."""

import argparse
import csv
import hashlib
import json
import os
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

from .arquivos import PERFIS
from .limpeza import limpar


def _serializar(valor):
    if isinstance(valor, Decimal):
        return str(valor)
    raise TypeError(f'Tipo não serializável: {type(valor).__name__}')


def _json(valor):
    return json.dumps(valor, ensure_ascii=False, indent=2, default=_serializar, allow_nan=False)


def relatorio(resultado: dict) -> str:
    resumo = resultado['resumo']
    linhas = ['# Relatório da limpeza', '', '## Resumo', '']
    linhas.extend(f'- {campo}: {valor}' for campo, valor in resumo.items())
    linhas.extend(['', '## Limitações e hipóteses', ''])
    linhas.extend(f'- {aviso}' for aviso in resultado['avisos'])
    linhas.extend(['', '## Eventos recebidos', '', '| Índice | Evento | Situação | Motivos |', '|---|---|---|---|'])
    for evento in resultado['eventos_recebidos']:
        identificador = str(evento['original'].get('evento_id', '(ausente)')).replace('|', '\\|').replace('\n', ' ')
        linhas.append(f"| {evento['origem']['indice']} | {identificador} | {evento['status']} | {', '.join(evento['motivos'])} |")
    linhas.extend(['', '## Decisões e evidências', ''])
    for indice, ocorrencia in enumerate(resultado['ocorrencias'], 1):
        linhas.extend([f"### {indice}. {ocorrencia['categoria']} — {ocorrencia['codigo']}", '', ocorrencia['motivo'], ''])
        for origem in ocorrencia['origens']:
            linhas.append(f"- {origem['arquivo']}:{origem['linha']} (registro {origem['indice']})")
        detalhes = {k: v for k, v in ocorrencia.items() if k not in ('categoria', 'codigo', 'motivo', 'origens')}
        if detalhes:
            linhas.extend(['', '```json', _json(detalhes), '```'])
        linhas.append('')
    linhas.extend(['## Integridade das entradas', '', '```json', _json(resultado['entradas_sha256']), '```', '',
                   'O resultado.json é a saída estruturada de referência. Valores Decimal são exportados como texto para preservar precisão.',
                   'Os originais permanecem nos arquivos de entrada identificados pelos hashes acima.', ''])
    return '\n'.join(linhas)


def validar_destinos(entradas: list[Path], saidas: list[Path]) -> None:
    if {p.resolve() for p in entradas} & {p.resolve() for p in saidas}:
        raise ValueError('Um destino de saída coincide com um arquivo de entrada, inclusive por link simbólico.')


def main() -> int:
    parser = argparse.ArgumentParser(description='Limpeza auditável do case BZR Group.')
    parser.add_argument('--entrada', type=Path, default=Path('dados'))
    parser.add_argument('--saida', type=Path, default=Path('saidas'))
    args = parser.parse_args()
    try:
        entrada, saida = args.entrada.resolve(), args.saida.resolve()
        if entrada == saida or entrada in saida.parents or saida in entrada.parents:
            raise ValueError('A saída deve ficar separada da entrada, sem sobreposição de diretórios.')
        validar_destinos([entrada / perfil[0] for perfil in PERFIS.values()],
                         [saida / 'resultado.json', saida / 'relatorio.md'])
        resultado = limpar(entrada)
        for nome, esperado in resultado['entradas_sha256'].items():
            if hashlib.sha256((entrada / nome).read_bytes()).hexdigest() != esperado:
                raise ValueError(f'Entrada mudou durante a execução: {nome}. Nenhuma saída publicada.')
        # Serializar tudo antes de publicar. Os arquivos individuais são substituídos
        # atomicamente; o JSON de referência é publicado por último.
        documentos = {'relatorio.md': relatorio(resultado), 'resultado.json': _json(resultado)+'\n'}
        saida.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.limpeza-', dir=saida.parent) as temporario:
            estagio = Path(temporario)
            for nome, conteudo in documentos.items():
                (estagio / nome).write_bytes(conteudo.encode('utf-8'))
            saida.mkdir(exist_ok=True)
            for nome in documentos:
                os.replace(estagio / nome, saida / nome)
        resumo = resultado['resumo']
        print(f"Concluído: {resumo['eventos_aceitos']} eventos aceitos, "
              f"{resumo['eventos_pendentes']} ocorrências de eventos pendentes e "
              f"{resumo['duplicatas_descartadas']} duplicatas descartadas. Saída: {saida}")
        return 2 if resumo['pendencias'] else 0
    except (OSError, ValueError, csv.Error) as exc:
        print(f'Erro: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
