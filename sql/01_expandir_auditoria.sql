-- PROPOSTA para PostgreSQL 16+. Instalar uma vez em ambiente de avaliação.
-- Não saneia nem inventa fonte/timestamp dos pagamentos históricos.
-- Ler docs/PREVENCAO_SQL.md antes de usar em outro ambiente.
BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';

CREATE TABLE integracao_lote (
    id BIGSERIAL PRIMARY KEY,
    fonte TEXT NOT NULL CHECK (fonte <> '' AND fonte = btrim(fonte)),
    arquivo_tipo TEXT NOT NULL CHECK (arquivo_tipo IN ('pagamentos', 'tribunal', 'hub', 'apresentacoes')),
    nome_arquivo TEXT NOT NULL CHECK (btrim(nome_arquivo) <> ''),
    conteudo_original BYTEA NOT NULL,
    sha256 TEXT GENERATED ALWAYS AS (encode(sha256(conteudo_original), 'hex')) STORED,
    recebido_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    situacao TEXT NOT NULL DEFAULT 'recebido'
        CHECK (situacao IN ('recebido', 'processado', 'processado_com_pendencias', 'falhou')),
    resumo JSONB NOT NULL DEFAULT '{}'::JSONB CHECK (jsonb_typeof(resumo) = 'object'),
    UNIQUE (fonte, arquivo_tipo, sha256),
    UNIQUE (id, fonte)
);

CREATE TABLE integracao_registro (
    id BIGSERIAL PRIMARY KEY,
    lote_id BIGINT NOT NULL,
    fonte TEXT NOT NULL,
    indice INTEGER NOT NULL CHECK (indice > 0),
    linha INTEGER NOT NULL CHECK (linha > 0),
    original JSONB NOT NULL CHECK (jsonb_typeof(original) = 'object'),
    situacao TEXT NOT NULL DEFAULT 'pendente'
        CHECK (situacao IN ('pendente', 'aceito', 'duplicado', 'rejeitado')),
    motivos JSONB NOT NULL DEFAULT '[]'::JSONB CHECK (jsonb_typeof(motivos) = 'array'),
    FOREIGN KEY (lote_id, fonte) REFERENCES integracao_lote (id, fonte),
    UNIQUE (lote_id, indice),
    UNIQUE (id, fonte)
);
-- O índice único (lote_id, indice) já cobre o acesso ao lote pela FK.
CREATE INDEX integracao_registro_pendentes_idx ON integracao_registro (lote_id)
    WHERE situacao = 'pendente';

ALTER TABLE pagamento
    ADD COLUMN fonte TEXT,
    ADD COLUMN atualizado_em_origem TIMESTAMPTZ,
    ADD COLUMN registro_origem_id BIGINT,
    ADD CONSTRAINT pagamento_registro_fonte_fk FOREIGN KEY (registro_origem_id, fonte)
        REFERENCES integracao_registro (id, fonte);

ALTER TABLE precatorio
    ADD COLUMN apresentacao_original TEXT,
    ADD COLUMN data_apresentacao DATE,
    ADD COLUMN criterio_data TEXT,
    ADD COLUMN fuso_negocio TEXT,
    ADD COLUMN prazo_pagamento DATE GENERATED ALWAYS AS (
        CASE WHEN data_apresentacao IS NULL THEN NULL ELSE
            make_date(extract(YEAR FROM data_apresentacao)::INTEGER +
                CASE WHEN data_apresentacao <= make_date(extract(YEAR FROM data_apresentacao)::INTEGER, 4, 2)
                     THEN 1 ELSE 2 END, 12, 31)
        END
    ) STORED;

-- Snapshot completo antes/depois. Não tem FK ao pagamento para sobreviver
-- a uma exclusão revisada. Os registros de origem não são excluídos.
CREATE TABLE pagamento_auditoria (
    id BIGSERIAL PRIMARY KEY,
    referencia_pagamento_id BIGINT NOT NULL,
    operacao TEXT NOT NULL CHECK (operacao IN ('INSERT', 'UPDATE', 'DELETE')),
    antes JSONB,
    depois JSONB,
    registrado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    usuario_banco TEXT NOT NULL DEFAULT current_user,
    motivo TEXT NOT NULL CHECK (btrim(motivo) <> '')
);
CREATE INDEX pagamento_auditoria_referencia_idx ON pagamento_auditoria (referencia_pagamento_id);

CREATE FUNCTION integracao_bloquear_mutacao_original() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Origem/auditoria imutável: registrar nova ocorrência ou decisão, sem sobrescrever evidências';
END;
$$;
CREATE TRIGGER lote_original_imutavel
    BEFORE UPDATE OF fonte, arquivo_tipo, conteudo_original, nome_arquivo, recebido_em OR DELETE
    ON integracao_lote FOR EACH ROW EXECUTE FUNCTION integracao_bloquear_mutacao_original();
CREATE TRIGGER registro_original_imutavel
    BEFORE UPDATE OF lote_id, fonte, indice, linha, original OR DELETE
    ON integracao_registro FOR EACH ROW EXECUTE FUNCTION integracao_bloquear_mutacao_original();
CREATE TRIGGER auditoria_imutavel BEFORE UPDATE OR DELETE ON pagamento_auditoria
    FOR EACH ROW EXECUTE FUNCTION integracao_bloquear_mutacao_original();

CREATE FUNCTION pagamento_registrar_auditoria() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
DECLARE justificativa TEXT;
BEGIN
    justificativa := nullif(btrim(current_setting('bzr.motivo_alteracao', true)), '');
    IF TG_OP IN ('UPDATE', 'DELETE') AND justificativa IS NULL THEN
        RAISE EXCEPTION 'Alteração financeira exige motivo revisado com SET LOCAL bzr.motivo_alteracao';
    END IF;
    INSERT INTO pagamento_auditoria (referencia_pagamento_id, operacao, antes, depois, motivo)
    VALUES (CASE WHEN TG_OP = 'DELETE' THEN OLD.id ELSE NEW.id END, TG_OP,
            CASE WHEN TG_OP <> 'INSERT' THEN to_jsonb(OLD) END,
            CASE WHEN TG_OP <> 'DELETE' THEN to_jsonb(NEW) END,
            coalesce(justificativa, 'Inclusão de evento validado'));
    RETURN NULL; -- Trigger AFTER: valor de retorno ignorado.
END;
$$;
CREATE TRIGGER pagamento_auditar AFTER INSERT OR UPDATE OR DELETE ON pagamento
    FOR EACH ROW EXECUTE FUNCTION pagamento_registrar_auditoria();

COMMIT;
