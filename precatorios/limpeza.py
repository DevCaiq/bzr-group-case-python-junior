"""Conciliação conservadora: nenhum conflito recebe vencedor implícito."""

from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path
import unicodedata

from .arquivos import ler_entradas
from .regras import data_pagamento, dinheiro, prazo, processo


def _nome(valor: str) -> str:
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD', valor.casefold())
                            if not unicodedata.combining(c)).split())


def limpar(pasta: Path) -> dict:
    entradas, hashes = ler_entradas(pasta)
    ocorrencias, base = [], {}

    def registrar(categoria, codigo, motivo, registros, **detalhes):
        ocorrencias.append({'categoria': categoria, 'codigo': codigo, 'motivo': motivo,
                            'origens': [r['origem'] for r in registros], **detalhes})

    def item(chave):
        if chave not in base:
            base[chave] = {'processo': chave, 'fontes': {'tribunal': [], 'hub': [], 'apresentacoes': []},
                           'valor_face': None, 'ente_devedor': None, 'prazo_calculado': None,
                           'pendencias': [], 'subtotal_pagamentos_aceitos': '0.00', 'saldo_definitivo': None}
        return base[chave]

    def pendencia(row, codigo):
        if codigo not in row['pendencias']:
            row['pendencias'].append(codigo)

    def conversao(registro, campo, convertido):
        original = registro['original'].get(campo)
        if original != convertido:
            registrar('corrigido', 'normalizacao', f'Normalização de {campo}.', [registro],
                      campo=campo, antes=original, depois=convertido)

    # Cada fonte mantém todas as ocorrências, inclusive cadastros repetidos.
    for fonte in ('tribunal', 'hub', 'apresentacoes'):
        campo_processo = 'numero_processo' if fonte == 'tribunal' else 'processo'
        for registro in entradas[fonte]:
            original = registro['original']
            try:
                chave = processo(original.get(campo_processo))
            except ValueError as exc:
                registrar('pendente', 'cadastro_invalido', str(exc), [registro], original=original)
                continue
            row = item(chave)
            normalizado = {'processo': chave}
            conversao(registro, campo_processo, chave)
            erros = []
            if fonte != 'apresentacoes':
                try:
                    normalizado['valor_face'] = format(dinheiro(original.get('valor_face')), '.2f')
                    conversao(registro, 'valor_face', normalizado['valor_face'])
                except ValueError as exc:
                    erros.append(str(exc))
                campo_ente = 'ente_devedor' if fonte == 'tribunal' else 'ente'
                ente = original.get(campo_ente)
                if not isinstance(ente, str) or not ente.strip():
                    erros.append('Ente devedor ausente ou inválido.')
                else:
                    normalizado['ente_devedor'] = ente
            if fonte in ('hub', 'apresentacoes'):
                normalizado['apresentado_em'] = original.get('apresentado_em')
            row['fontes'][fonte].append({**registro, 'normalizado': normalizado, 'erros': erros})
            if erros:
                pendencia(row, 'cadastro_invalido')
                registrar('pendente', 'cadastro_invalido', '; '.join(erros), [registro], original=original)

    for row in base.values():
        fontes = row['fontes']
        cadastros = fontes['tribunal'] + fontes['hub']
        for fonte, registros in fontes.items():
            if len(registros) > 1:
                pendencia(row, 'cadastro_repetido')
                registrar('pendente', 'cadastro_repetido', f'Mais de uma ocorrência na fonte {fonte}.', registros)
        if not fontes['tribunal'] or not fontes['hub']:
            pendencia(row, 'cobertura_divergente')
            registrar('pendente', 'cobertura_divergente', 'Processo não consta em ambos os cadastros.',
                      cadastros or fontes['apresentacoes'])
        valores = {r['normalizado'].get('valor_face') for r in cadastros}
        if len(valores) == 1 and None not in valores:
            row['valor_face'] = next(iter(valores))
        elif cadastros:
            pendencia(row, 'valor_face_divergente')
            registrar('pendente', 'valor_face_divergente', 'Valor de face conflitante ou inválido.', cadastros)
        entes = [r['normalizado'].get('ente_devedor') for r in cadastros]
        if entes and all(isinstance(e, str) for e in entes) and len({_nome(e) for e in entes}) == 1:
            # Rótulo para exibição; as versões de origem permanecem na base.
            row['ente_devedor'] = entes[0]
            if len(set(entes)) > 1:
                registrar('corrigido', 'nome_equivalente', 'Nomes equivalentes em comparação sem caixa/acentos; rótulos originais preservados.', cadastros)
        elif cadastros:
            pendencia(row, 'ente_divergente')
            registrar('pendente', 'ente_divergente', 'Entes conflitantes ou inválidos; nenhuma fonte escolhida.', cadastros)
        apresentacoes = fontes['hub'] + fontes['apresentacoes']
        datas = [r['normalizado']['apresentado_em'] for r in apresentacoes]
        if not datas or any(not isinstance(d, str) for d in datas) or len(set(datas)) != 1:
            pendencia(row, 'apresentacao_divergente')
            registrar('pendente', 'apresentacao_divergente', 'Apresentação ausente ou conflitante.', apresentacoes or cadastros)
        else:
            try:
                row['prazo_calculado'] = prazo(datas[0])
            except ValueError as exc:
                pendencia(row, 'prazo_pendente')
                registrar('pendente', 'prazo_pendente', str(exc), apresentacoes)
            else:
                for registro in fontes['hub']:
                    if registro['original'].get('prazo_pagamento') != row['prazo_calculado']:
                        registrar('corrigido', 'prazo_corrigido', 'Prazo recalculado pela regra inclusiva do enunciado.', [registro],
                                  antes=registro['original'].get('prazo_pagamento'), depois=row['prazo_calculado'])

    grupos = defaultdict(list)
    for registro in entradas['pagamentos']:
        identificador = registro['original'].get('evento_id')
        # IDs vazios não identificam um grupo comum.
        chave = identificador if isinstance(identificador, str) and identificador.strip() else ('sem_id', registro['origem']['indice'])
        grupos[chave].append(registro)

    aceitos, recebidos = [], []
    for registros in grupos.values():
        primeiro = registros[0]['original']
        conflito = any(r['original'] != primeiro for r in registros[1:])
        motivos_grupo = ['versoes_conflitantes'] if conflito else []
        normalizados, motivos_individuais = [], []
        for registro in registros:
            original = registro['original']
            motivos, normalizado = [], {}
            evento_id = original.get('evento_id')
            if not isinstance(evento_id, str) or not evento_id.strip():
                motivos.append('evento_id_invalido')
            else:
                normalizado['evento_id'] = evento_id
            for campo, func in [('processo', processo), ('valor', dinheiro), ('data_pagamento', data_pagamento)]:
                try:
                    valor = func(original.get(campo))
                    normalizado[campo] = format(valor, '.2f') if isinstance(valor, Decimal) else valor
                    conversao(registro, campo, normalizado[campo])
                except ValueError:
                    motivos.append(f'{campo}_invalido')
            tipo = original.get('tipo')
            normalizado['tipo'] = tipo
            if tipo != 'pagamento':
                motivos.append('estorno_sem_regra_confirmada' if tipo == 'estorno' else 'tipo_invalido')
            atualizado = original.get('atualizado_em')
            try:
                if not isinstance(atualizado, str):
                    raise ValueError('Timestamp ausente.')
                instante = datetime.fromisoformat(atualizado.replace('Z', '+00:00'))
                if instante.utcoffset() is None:
                    raise ValueError('Timestamp sem fuso.')
                normalizado['atualizado_em'] = atualizado
            except ValueError:
                motivos.append('atualizado_em_invalido')
            chave = normalizado.get('processo')
            if chave and (chave not in base or not (base[chave]['fontes']['tribunal'] or base[chave]['fontes']['hub'])):
                motivos.append('processo_sem_cadastro')
            motivos_individuais.append(motivos)
            normalizados.append(normalizado)

        # Qualquer versão inválida bloqueia o grupo inteiro, inclusive a versão válida.
        motivos_grupo = sorted(set(motivos_grupo + [m for ms in motivos_individuais for m in ms]))
        if motivos_grupo:
            for registro, normalizado in zip(registros, normalizados):
                recebidos.append({**registro, 'normalizado': normalizado, 'status': 'pendente', 'motivos': motivos_grupo})
                chave = normalizado.get('processo')
                if chave in base:
                    for motivo in motivos_grupo:
                        pendencia(base[chave], motivo)
            for motivo in motivos_grupo:
                registrar('pendente', motivo, 'Evento não aceito; exige revisão antes da consolidação financeira.', registros,
                          originais=[r['original'] for r in registros])
            continue
        normalizado = normalizados[0]
        aceitos.append({**normalizado, 'origens': [r['origem'] for r in registros]})
        for indice, (registro, convertido) in enumerate(zip(registros, normalizados)):
            recebidos.append({**registro, 'normalizado': convertido,
                              'status': 'aceito' if indice == 0 else 'duplicata_descartada', 'motivos': []})
            if indice:
                registrar('descartado', 'duplicata_identica', 'Cópia idêntica não somada; conteúdo e origem preservados.', [registros[0], registro])
        row = base[normalizado['processo']]
        row['subtotal_pagamentos_aceitos'] = format(Decimal(row['subtotal_pagamentos_aceitos']) + Decimal(normalizado['valor']), '.2f')

    for row in base.values():
        row['pendencias'].sort()
    recebidos.sort(key=lambda r: r['origem']['indice'])
    resumo = {'processos': len(base), 'eventos_recebidos': len(recebidos), 'eventos_aceitos': len(aceitos),
              'eventos_pendentes': sum(r['status'] == 'pendente' for r in recebidos),
              'duplicatas_descartadas': sum(r['status'] == 'duplicata_descartada' for r in recebidos),
              'pendencias': sum(o['categoria'] == 'pendente' for o in ocorrencias)}
    return {'versao': 1, 'entradas_sha256': hashes, 'resumo': resumo,
            'base': [base[k] for k in sorted(base)], 'eventos_aceitos': sorted(aceitos, key=lambda r: r['evento_id']),
            'eventos_recebidos': recebidos, 'ocorrencias': ocorrencias,
            'avisos': ['Subtotais parciais da janela fornecida; não são saldo histórico nem líquido de estornos.',
                       'Unicidade de evento_id assumida apenas no lote local para detectar repetições; escopo externo pendente.',
                       'CNJ validado apenas por formato; nomes normalizados apenas para comparação.',
                       'Tribunal lido como CP1252 por perfil provisório; não distingue ISO-8859-1 nos bytes presentes.',
                       'Relatório contém dados de origem e hipóteses de formato; não é autorização de carga em produção.']}
