-- Somente leitura. Executar contra uma cópia do schema.sql original.
-- Não pressupõe que a fase 01 já foi instalada.
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

-- Falhas de formato: apenas 20 dígitos, sem inventar zeros ou remover letras.
SELECT id, numero_processo, ente_devedor, valor_face
FROM precatorio
WHERE numero_processo::TEXT !~ '^[0-9]{20}$'
   OR btrim(ente_devedor) = ''
   OR NOT (valor_face > 0 AND valor_face < 10000000000000);

-- Colisões potenciais de representação. Não fundir automaticamente.
SELECT replace(replace(numero_processo::TEXT, '-', ''), '.', '') AS chave_proposta,
       array_agg(id ORDER BY id) AS ids, count(*) AS quantidade
FROM precatorio
GROUP BY 1 HAVING count(*) > 1;

-- Sem fonte no modelo legado, o mesmo ID pode ser colisão de namespace,
-- duplicata ou atualização. A consulta NÃO escolhe um sobrevivente.
SELECT evento_id, count(*) AS ocorrencias,
       array_agg(id ORDER BY id) AS ids,
       count(DISTINCT (precatorio_id, tipo, valor, pago_em)) AS variantes_financeiras
FROM pagamento GROUP BY evento_id HAVING count(*) > 1;

SELECT id, evento_id, precatorio_id, tipo, valor, pago_em
FROM pagamento
WHERE btrim(evento_id) = ''
   OR NOT (valor > 0 AND valor < 10000000000000);

-- O FK original deveria impedir órfãos; confirmar antes da migração real.
SELECT p.id, p.precatorio_id FROM pagamento p
LEFT JOIN precatorio pr ON pr.id = p.precatorio_id WHERE pr.id IS NULL;

SELECT 'precatorio' AS tabela, count(*) AS linhas FROM precatorio
UNION ALL SELECT 'pagamento', count(*) FROM pagamento;

COMMIT;
