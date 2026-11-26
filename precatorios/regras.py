"""Conversões estritas; decisões ambíguas permanecem fora da base aceita."""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation


def processo(valor: str) -> str:
    if not isinstance(valor, str) or not re.fullmatch(
        r'(?:[0-9]{20}|[0-9]{7}-[0-9]{2}\.[0-9]{4}\.[0-9]\.[0-9]{2}\.[0-9]{4})', valor
    ):
        raise ValueError('Processo deve ter 20 dígitos ou a máscara CNJ completa.')
    return valor.replace('-', '').replace('.', '')


def dinheiro(valor: object) -> Decimal:
    if isinstance(valor, bool) or not isinstance(valor, (str, int, Decimal)):
        raise ValueError('Valor monetário ausente ou tipo não suportado.')
    texto = str(valor)
    if isinstance(valor, str):
        if re.fullmatch(r'(?:[0-9]{1,3}(?:\.[0-9]{3})*|[0-9]+),[0-9]{2}', texto):
            texto = texto.replace('.', '').replace(',', '.')
        elif not re.fullmatch(r'[0-9]+(?:\.[0-9]{1,2})?', texto):
            raise ValueError('Formato monetário inválido ou ambíguo.')
    try:
        numero = Decimal(texto)
        if not numero.is_finite() or numero <= 0 or numero >= Decimal('10000000000000'):
            raise ValueError('Valor deve ser positivo, finito e caber em NUMERIC(15,2).')
        centavos = numero.quantize(Decimal('0.01'))
        if numero != centavos:
            raise ValueError('Valor tem fração de centavo; arredondamento não autorizado.')
        return centavos
    except InvalidOperation as exc:
        raise ValueError('Valor monetário inválido.') from exc


def data_pagamento(valor: str) -> str:
    if not isinstance(valor, str):
        raise ValueError('Data ausente ou tipo inválido.')
    if re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', valor):
        return date.fromisoformat(valor).isoformat()
    if re.fullmatch(r'[0-9]{2}/[0-9]{2}/[0-9]{4}', valor):
        return datetime.strptime(valor, '%d/%m/%Y').date().isoformat()
    raise ValueError('Data deve ser ISO ou DD/MM/AAAA.')


def prazo(apresentacao: str) -> str:
    if not isinstance(apresentacao, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', apresentacao):
        raise ValueError('Prazo não calculado: apresentação inválida ou fuso não confirmado.')
    dia = date.fromisoformat(apresentacao)
    acrescimo = 1 if (dia.month, dia.day) <= (4, 2) else 2
    return date(dia.year + acrescimo, 12, 31).isoformat()
