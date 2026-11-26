-- PROPOSTA: somente após revisão do legado e confirmação do namespace.
-- Hipótese EXPLÍCITA: evento_id é único dentro de uma fonte/tribunal.
-- Se a identidade incluir o processo, revisar esta restrição antes de usar.
-- Não possui DELETE de duplicatas nem UPDATE para escolher uma versão.
BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';
-- Modelo simples para o volume do case: janela de manutenção e escrita pausada.
LOCK TABLE precatorio, pagamento IN ACCESS EXCLUSIVE MODE;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pagamento
               WHERE fonte IS NULL OR btrim(fonte) = ''
                  OR atualizado_em_origem IS NULL OR registro_origem_id IS NULL) THEN
        RAISE EXCEPTION 'Legado sem proveniência: recuperar fonte, versão e registro de origem antes de restringir';
    END IF;
    IF EXISTS (SELECT 1 FROM pagamento GROUP BY fonte, evento_id HAVING count(*) > 1) THEN
        RAISE EXCEPTION 'Identidades repetidas: revisar versões e preservar histórico antes de restringir';
    END IF;
END;
$$;

ALTER TABLE pagamento
    ALTER COLUMN fonte SET NOT NULL,
    ALTER COLUMN atualizado_em_origem SET NOT NULL,
    ALTER COLUMN registro_origem_id SET NOT NULL,
    ADD CONSTRAINT pagamento_identidade_uk UNIQUE (fonte, evento_id),
    ADD CONSTRAINT pagamento_origem_uk UNIQUE (registro_origem_id),
    ADD CONSTRAINT pagamento_evento_preenchido_ck CHECK (btrim(evento_id) <> ''),
    ADD CONSTRAINT pagamento_fonte_preenchida_ck CHECK (fonte <> '' AND fonte = btrim(fonte)),
    ADD CONSTRAINT pagamento_valor_finito_ck CHECK (valor > 0 AND valor < 10000000000000);
CREATE INDEX pagamento_precatorio_idx ON pagamento (precatorio_id);

ALTER TABLE precatorio
    ADD CONSTRAINT precatorio_processo_canonico_ck CHECK (numero_processo::TEXT ~ '^[0-9]{20}$'),
    ADD CONSTRAINT precatorio_ente_preenchido_ck CHECK (btrim(ente_devedor) <> ''),
    ADD CONSTRAINT precatorio_valor_face_finito_ck CHECK (valor_face > 0 AND valor_face < 10000000000000),
    ADD CONSTRAINT precatorio_apresentacao_coerente_ck CHECK (
        (apresentacao_original IS NULL AND data_apresentacao IS NULL AND criterio_data IS NULL AND fuso_negocio IS NULL)
        OR
        (apresentacao_original IS NOT NULL AND btrim(apresentacao_original) <> '' AND data_apresentacao IS NOT NULL
         AND criterio_data IS NOT NULL
         AND ((criterio_data = 'data_sem_hora' AND fuso_negocio IS NULL)
           OR (criterio_data = 'fuso_confirmado' AND fuso_negocio IS NOT NULL AND btrim(fuso_negocio) <> '')))
    );

COMMIT;
