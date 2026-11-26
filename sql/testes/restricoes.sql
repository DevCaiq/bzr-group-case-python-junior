-- Executar SOMENTE em banco descartável, após schema.sql e as fases 01/02.
-- Os dados de teste são revertidos. Falha de assertiva gera erro SQL.
BEGIN;
SET LOCAL plpgsql.check_asserts = on;

CREATE FUNCTION pg_temp.exigir_rejeicao(comando TEXT, codigo_esperado TEXT)
RETURNS VOID LANGUAGE plpgsql AS $$
BEGIN
    BEGIN
        EXECUTE comando;
    EXCEPTION WHEN OTHERS THEN
        IF SQLSTATE = codigo_esperado THEN RETURN; END IF;
        RAISE;
    END;
    RAISE EXCEPTION 'Comando deveria falhar com %: %', codigo_esperado, comando;
END;
$$;

DO $teste$
DECLARE
    lote_a BIGINT;
    lote_b BIGINT;
    registro_a BIGINT;
    registro_a2 BIGINT;
    registro_b BIGINT;
    processo_id BIGINT;
    pagamento_id BIGINT;
    data_prazo DATE;
BEGIN
    INSERT INTO integracao_lote (fonte, arquivo_tipo, nome_arquivo, conteudo_original)
    VALUES ('tribunal_teste_a', 'pagamentos', 'pagamentos.json', convert_to('[]', 'UTF8'))
    RETURNING id INTO lote_a;

    PERFORM pg_temp.exigir_rejeicao(
        $$INSERT INTO integracao_lote (fonte, arquivo_tipo, nome_arquivo, conteudo_original)
          VALUES ('tribunal_teste_a', 'pagamentos', 'outro_nome.json', convert_to('[]', 'UTF8'))$$,
        '23505');

    -- Mesmo conteúdo de outra fonte é outro lote legítimo.
    INSERT INTO integracao_lote (fonte, arquivo_tipo, nome_arquivo, conteudo_original)
    VALUES ('tribunal_teste_b', 'pagamentos', 'pagamentos.json', convert_to('[]', 'UTF8'))
    RETURNING id INTO lote_b;

    INSERT INTO integracao_registro (lote_id, fonte, indice, linha, original)
    VALUES (lote_a, 'tribunal_teste_a', 1, 2, '{"evento_id":"ev-teste","valor":10}')
    RETURNING id INTO registro_a;
    INSERT INTO integracao_registro (lote_id, fonte, indice, linha, original)
    VALUES (lote_a, 'tribunal_teste_a', 2, 3, '{"evento_id":"ev-teste","valor":11}')
    RETURNING id INTO registro_a2;
    INSERT INTO integracao_registro (lote_id, fonte, indice, linha, original)
    VALUES (lote_b, 'tribunal_teste_b', 1, 2, '{"evento_id":"ev-teste","valor":10}')
    RETURNING id INTO registro_b;

    PERFORM pg_temp.exigir_rejeicao(format(
        'INSERT INTO integracao_registro (lote_id, fonte, indice, linha, original) VALUES (%s,%L,3,4,%L)',
        lote_a, 'tribunal_teste_b', '{}'), '23503');
    PERFORM pg_temp.exigir_rejeicao(format(
        'UPDATE integracao_registro SET original = %L WHERE id = %s', '{}', registro_a), 'P0001');
    PERFORM pg_temp.exigir_rejeicao(format(
        'DELETE FROM integracao_lote WHERE id = %s', lote_a), 'P0001');

    INSERT INTO precatorio (numero_processo, ente_devedor, valor_face)
    VALUES ('00123451020198260053', 'Ente de teste', 100) RETURNING id INTO processo_id;
    PERFORM pg_temp.exigir_rejeicao(
        $$INSERT INTO precatorio (numero_processo, ente_devedor, valor_face)
          VALUES ('123', 'Ente', 100)$$, '23514');
    PERFORM pg_temp.exigir_rejeicao(
        $$INSERT INTO precatorio (numero_processo, ente_devedor, valor_face)
          VALUES ('99999999999999999999', ' ', 100)$$, '23514');
    PERFORM pg_temp.exigir_rejeicao(
        $$INSERT INTO precatorio (numero_processo, ente_devedor, valor_face)
          VALUES ('99999999999999999999', 'Ente', 'NaN')$$, '23514');

    UPDATE precatorio SET apresentacao_original = '2025-04-02', data_apresentacao = '2025-04-02',
        criterio_data = 'data_sem_hora' WHERE id = processo_id;
    SELECT prazo_pagamento INTO data_prazo FROM precatorio WHERE id = processo_id;
    ASSERT data_prazo = DATE '2026-12-31', 'Corte deve incluir 2 de abril';
    UPDATE precatorio SET apresentacao_original = '2025-04-03', data_apresentacao = '2025-04-03'
        WHERE id = processo_id;
    SELECT prazo_pagamento INTO data_prazo FROM precatorio WHERE id = processo_id;
    ASSERT data_prazo = DATE '2027-12-31', 'Depois do corte: ano +2';
    PERFORM pg_temp.exigir_rejeicao(format(
        'UPDATE precatorio SET criterio_data = %L, fuso_negocio = NULL WHERE id = %s',
        'fuso_confirmado', processo_id), '23514');

    INSERT INTO pagamento (precatorio_id, evento_id, tipo, valor, pago_em,
                           fonte, registro_origem_id, atualizado_em_origem)
    VALUES (processo_id, 'ev-teste', 'pagamento', 10, '2025-03-10',
            'tribunal_teste_a', registro_a, '2025-03-10T10:00:00-03:00')
    RETURNING id INTO pagamento_id;
    -- Outra fonte pode ter o mesmo ID, conforme a hipótese de namespace.
    INSERT INTO pagamento (precatorio_id, evento_id, tipo, valor, pago_em,
                           fonte, registro_origem_id, atualizado_em_origem)
    VALUES (processo_id, 'ev-teste', 'pagamento', 10, '2025-03-10',
            'tribunal_teste_b', registro_b, '2025-03-10T10:00:00-03:00');

    -- Bloqueia repetição da identidade sem depender da origem da ocorrência.
    PERFORM pg_temp.exigir_rejeicao(format(
        'INSERT INTO pagamento (precatorio_id,evento_id,tipo,valor,pago_em,fonte,registro_origem_id,atualizado_em_origem)
         VALUES (%s,%L,%L,11,%L,%L,%s,%L)', processo_id, 'ev-teste', 'pagamento',
         '2025-03-10', 'tribunal_teste_a', registro_a2, '2025-03-11T10:00:00-03:00'), '23505');
    PERFORM pg_temp.exigir_rejeicao(format(
        'INSERT INTO pagamento (precatorio_id,evento_id,tipo,valor,pago_em) VALUES (%s,%L,%L,1,%L)',
         processo_id, 'sem-rastro', 'pagamento', '2025-03-10'), '23502');
    PERFORM pg_temp.exigir_rejeicao(format(
        'UPDATE pagamento SET valor = 11 WHERE id = %s', pagamento_id), 'P0001');

    -- Alteração revisada preserva as duas imagens, sem seleção automática de versão.
    PERFORM set_config('bzr.motivo_alteracao', 'Revisão manual de teste', true);
    UPDATE pagamento SET valor = 11 WHERE id = pagamento_id;
    ASSERT EXISTS (SELECT 1 FROM pagamento_auditoria
        WHERE referencia_pagamento_id = pagamento_id AND operacao = 'UPDATE'
          AND antes ->> 'valor' = '10.00' AND depois ->> 'valor' = '11.00'),
        'Alteração deve preservar valor anterior e posterior';
    PERFORM pg_temp.exigir_rejeicao(format(
        'UPDATE pagamento SET valor = %L WHERE id = %s', 'NaN', pagamento_id), '23514');
    PERFORM pg_temp.exigir_rejeicao('DELETE FROM pagamento_auditoria', 'P0001');
END;
$teste$;

ROLLBACK;
