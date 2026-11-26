// Ferramenta opcional de desenvolvimento. Não é dependência do programa Python.
// Uso: node sql/testes/validar.mjs <pasta-com-node_modules-do-pglite>
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { resolve, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

process.on('uncaughtException', error => {
    console.error('Falha na validação SQL:', error.code ?? '', error.message);
    if (error.where) console.error(error.where);
    process.exitCode = 1;
});

if (!process.argv[2]) throw new Error('Informe a pasta de instalação temporária do PGlite.');
const { PGlite } = await import(pathToFileURL(resolve(process.argv[2], 'node_modules/@electric-sql/pglite/dist/index.js')).href);
const raiz = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const sql = async nome => readFile(resolve(raiz, nome), 'utf8');
const esquema = await sql('schema.sql');
const expandir = await sql('sql/01_expandir_auditoria.sql');
const restringir = await sql('sql/02_restricoes_pos_saneamento.sql');

const db = new PGlite();
try {
    console.log((await db.query('SELECT version()')).rows[0].version);
    await db.exec(esquema);
    await db.exec(await sql('sql/00_diagnostico_legado.sql'));
    await db.exec(expandir);
    await db.exec(restringir);
    await db.exec(await sql('sql/testes/restricoes.sql'));
    console.log('OK: esquema, diagnóstico e restrições; unicidade, origem, dinheiro, prazo, imutabilidade e auditoria.');
} finally { await db.close(); }

// A fase 02 deve abortar por completo, preservando linhas e nulabilidade.
for (const caso of ['sem_origem', 'duplicado', 'cadastro_invalido']) {
    const legado = new PGlite();
    try {
        await legado.exec(esquema);
        await legado.exec(`INSERT INTO precatorio (numero_processo, ente_devedor, valor_face)
            VALUES ('00123451020198260053','Ente teste',100);`);
        await legado.exec(expandir);
        if (caso === 'sem_origem') {
            await legado.exec(`INSERT INTO pagamento (precatorio_id,evento_id,tipo,valor,pago_em)
                VALUES (1,'ev-legado','pagamento',10,'2025-03-10');`);
        } else {
            await legado.exec(`INSERT INTO integracao_lote (fonte,arquivo_tipo,nome_arquivo,conteudo_original)
                VALUES ('tribunal_teste','pagamentos','pagamentos.json',convert_to('[]','UTF8'));
                INSERT INTO integracao_registro (lote_id,fonte,indice,linha,original)
                VALUES (1,'tribunal_teste',1,2,'{}'), (1,'tribunal_teste',2,3,'{}');
                INSERT INTO pagamento (precatorio_id,evento_id,tipo,valor,pago_em,fonte,registro_origem_id,atualizado_em_origem)
                VALUES (1,'ev-legado','pagamento',10,'2025-03-10','tribunal_teste',1,now());`);
            if (caso === 'duplicado') {
                await legado.exec(`INSERT INTO pagamento (precatorio_id,evento_id,tipo,valor,pago_em,fonte,registro_origem_id,atualizado_em_origem)
                    VALUES (1,'ev-legado','pagamento',11,'2025-03-10','tribunal_teste',2,now());`);
            } else {
                await legado.exec("UPDATE precatorio SET numero_processo='123' WHERE id=1;");
            }
        }
        await assert.rejects(legado.exec(restringir), e => e.code === (caso === 'cadastro_invalido' ? '23514' : 'P0001'));
        await legado.exec('ROLLBACK');
        const quantidade = (await legado.query('SELECT count(*)::INTEGER AS n FROM pagamento')).rows[0].n;
        assert.equal(quantidade, caso === 'duplicado' ? 2 : 1);
        const coluna = (await legado.query(`SELECT is_nullable FROM information_schema.columns
            WHERE table_schema='public' AND table_name='pagamento' AND column_name='fonte'`)).rows[0];
        assert.equal(coluna.is_nullable, 'YES');
        console.log(`OK: legado ${caso} bloqueia fase 02 sem excluir registros nem aplicar alterações parciais.`);
    } finally { await legado.close(); }
}
