# Proposta de prevenção no banco e no importador

Esta é uma proposta para avaliação, não uma carga de produção. O `schema.sql` original permanece intacto. A CLI Python continua gerando arquivos locais e não se conecta ao banco.

## Decisões e hipóteses

O modelo mantém `precatorio` como cadastro e `pagamento` como a representação financeira aceita de um evento. Lotes e registros de origem ficam separados, inclusive quando inválidos ou pendentes. Não há regra de “último timestamp vence” nem cálculo automático de saldo líquido.

**Hipótese que precisa ser confirmada antes da fase 02:** a identidade de um evento é `(fonte, evento_id)`, em que `fonte` representa um tribunal estável, não o nome do arquivo, o operador ou a tentativa de importação. Se o tribunal informar que a identidade também depende do processo, o modelo e os testes devem mudar. Uma `UNIQUE(evento_id)` global poderia rejeitar eventos legítimos de tribunais diferentes.

Outras confirmações: semântica de atualização/estorno; fonte autoritativa de cada cadastro; valores de face estritamente positivos; significado da apresentação e fuso de negócio. Enquanto não confirmadas, as pendências identificadas no diagnóstico não viram lançamentos definitivos.

## Arquivos SQL e ordem de aplicação

| Arquivo | Finalidade | Efeito no legado |
|---|---|---|
| `sql/00_diagnostico_legado.sql` | Inspeção em transação somente de leitura | Lista formatos inválidos, IDs repetidos, valores suspeitos e contagens; não corrige |
| `sql/01_expandir_auditoria.sql` | Cria lotes, registros e auditoria; acrescenta metadados e apresentação | Metadados financeiros antigos começam nulos; não há preenchimento inventado |
| `sql/02_restricoes_pos_saneamento.sql` | Exige proveniência, identidade única e consistência dos campos | Aborta se o legado não atender aos requisitos; não escolhe sobreviventes |
| `sql/testes/restricoes.sql` | Casos funcionais com rollback em banco descartável | Não deve ser executado contra banco de operação |
| `sql/testes/validar.mjs` | Validador opcional em PGlite, incluindo migrações bloqueadas | Cria apenas bancos embarcados temporários em memória |

Os scripts de alteração são executados **uma vez**, em ordem, por uma ferramenta de migração ou por `psql -v ON_ERROR_STOP=1`. Não usam `IF NOT EXISTS` para esconder diferenças de um esquema parcialmente instalado. O rollback transacional evita metade de uma fase aplicada se ela falhar; ao reexecutar uma fase já concluída, o erro de objeto existente é esperado. Cada fase tem transação própria.

### Antes de alterar dados existentes

1. Fazer backup e comprovar restauração em uma cópia. Executar a fase 00 e guardar os resultados, as contagens e as evidências de origem. Conferir a versão e o esquema reais: só temos o DDL fornecido pelo case, sem dados de produção.
2. Instalar a fase 01 na cópia. Ela acrescenta estruturas e passa a auditar novas alterações financeiras; não reconstrói retroativamente as operações anteriores à sua instalação.
3. Recuperar fonte, arquivo original e timestamp da versão para cada evento histórico. `criado_em` é a data de gravação no banco e não substitui `atualizado_em` do tribunal. Se não houver evidência suficiente, manter a migração bloqueada; não usar valores fictícios para preencher os campos obrigatórios.
4. Revisar grupos duplicados. Cópias idênticas podem ter um único representante financeiro, mantendo todas as ocorrências de origem. Versões diferentes exigem decisão de negócio. Antes de retirar qualquer linha financeira duplicada, preservar seu snapshot, verificar referências externas e registrar justificativa e responsável. Esta proposta não executa exclusões em massa nem fornece uma escolha automática.
5. Fazer o preenchimento aprovado em transação, com `SET LOCAL bzr.motivo_alteracao = 'referência da revisão aprovada';`. O trigger exige motivo nas atualizações/exclusões e armazena as imagens anteriores e posteriores.
6. Confirmar que o importador e os consumidores já enviam os novos metadados; pausar escritores legados na janela de manutenção. Só então executar a fase 02. Validar contagens, vínculos, grupos revisados e valores por processo contra as decisões aprovadas. Comparar somas sem interpretar estornos ainda não definidos.

As fases usam `lock_timeout` de 5 segundos e `statement_timeout` de 30 segundos para falhar se a janela não comportar a operação. A fase 02 adquire bloqueios exclusivos e valida as tabelas dentro da transação. Isso é deliberadamente simples para o volume do case; um banco grande exige plano próprio de índices concorrentes e validação gradual de constraints, com medições. Não prometer operação sem bloqueio.

## Relação entre controles e problemas

| Problema do diagnóstico | Controle proposto |
|---|---|
| Reexecução do mesmo arquivo | SHA-256 gerado sobre os bytes arquivados e unicidade de `(fonte, arquivo_tipo, sha256)` |
| Sobreposição da janela de sete dias | Unicidade da identidade financeira `(fonte, evento_id)`, mesmo entre lotes diferentes |
| Eventos corrigidos ou conflitantes | Todas as ocorrências em `integracao_registro`; sem atualização automática da representação aceita |
| Origem desconhecida | Pagamento exige referência ao registro, fonte e timestamp da versão após a fase 02 |
| Fonte inconsistente com a origem | FKs compostas entre lote, registro e pagamento garantem a mesma fonte |
| Alterações financeiras sem explicação | Trigger com motivo obrigatório em UPDATE/DELETE e snapshots em `pagamento_auditoria` |
| Perda de evidências | Bytes do arquivo em `BYTEA`, objeto decodificado, índice e linha; triggers bloqueiam UPDATE dos campos de origem e DELETE das evidências |
| Processo e valores inválidos | Processo canônico com 20 dígitos, valores positivos e finitos, nomes/IDs não vazios |
| Prazo errado na fronteira | Prazo gerado a partir de uma data civil validada, com corte inclusivo em 2 de abril |
| Fuso não confirmado | Apresentação pode permanecer totalmente nula; data resolvida exige critério e, quando aplicável, fuso explicitamente informado |

Os bytes arquivados preservam inclusive a codificação original. `JSONB` é uma representação para consulta, não preserva a formatação, a ordem das chaves ou chaves repetidas; o leitor deve rejeitar JSON com chaves repetidas e consultar os bytes para evidência exata.

Os índices únicos já criados cobrem as chaves de identidade e os acessos ao lote/registro. O índice em `pagamento.precatorio_id` atende à FK e às consultas por processo. Há um índice parcial para pendências e um índice de auditoria por pagamento; não foram acrescentados índices especulativos para todos os campos.

## Contrato do futuro importador com banco

O programa atual limpa arquivos; os passos abaixo são uma proposta de integração, ainda não implementada.

1. Validar estrutura, perfis e hashes fora da transação financeira. Arquivar os bytes e registrar o lote sem substituir o conteúdo de um lote anterior. Um lote repetido reutiliza sua identidade; uma nova tentativa não autoriza somar eventos novamente.
2. Em uma transação curta, bloquear o lote com `SELECT ... FOR UPDATE`; persistir cada ocorrência identificada por lote/índice, incluindo inválidos e motivos. Não sobrescrever `original` em conflito de índice.
3. Normalizar e validar cada registro com as mesmas regras da limpeza. A origem do cadastro e as pendências precisam ser consideradas; SQL e FK não decidem a autoridade do tribunal contra o Hub.
4. Para cada evento, procurar a identidade `(fonte, evento_id)`. Se ainda não existe e o evento está validado e liberado, inserir uma vez com a referência de origem. Se já existe, comparar campos de negócio e versão: repetição idêntica vira `duplicado`; qualquer diferença vira `pendente`, sem soma e sem `ON CONFLICT DO UPDATE` automático. Estornos continuam pendentes até confirmação da regra.
5. Duas transações de lotes diferentes podem disputar o mesmo evento. A unicidade é a última proteção. O importador precisa tratar `unique_violation` com savepoint ou nova transação e reler a identidade para classificá-la; ignorar a exceção silenciosamente não é idempotência auditável.
6. Confirmar lançamentos, situações dos registros e resumo do lote na mesma transação. Publicar alerta/resumo após o commit, com contagem de aceitos, duplicados, rejeitados e pendentes. Falha financeira reverte esse conjunto; registrar a falha do lote em outra transação, sem fingir conclusão. Monitorar lotes presos em `recebido` após quedas.

Não há API de persistência, processamento concorrente ou teste de carga implementados nesta entrega. O trigger exige uma justificativa, mas não é um mecanismo de aprovação humana: a aplicação deve controlar quem pode revisar, registrar a identidade do revisor e associar a decisão a uma solicitação. `usuario_banco` identifica a conexão; se o serviço usa uma única role, não identifica sozinho o operador. Roles operacionais não devem ser donas das tabelas nem ter permissão de DDL/TRUNCATE ou de desabilitar triggers. A proposta não cria roles ou altera acessos de um ambiente real.

`NUMERIC(15,2)` pode arredondar antes da avaliação de um CHECK. Portanto, a validação de frações de centavo deve ocorrer no leitor com `Decimal`, antes da conversão SQL. O limite superior dos CHECKs também exclui `NaN`, que não é rejeitado apenas por `valor > 0` no PostgreSQL.

O prazo gerado implementa somente a regra simplificada do exercício. O banco não converte timestamps ambíguos para uma data civil nem infere o fuso. Preencher `data_apresentacao` e `criterio_data` é uma decisão validada pelo importador/revisão; o CHECK verifica coerência dos campos, não a interpretação jurídica ou a conversão do timestamp.

## Falha, reversão e implantação

Uma falha antes do COMMIT reverte a fase correspondente. Isso não desfaz fases anteriores já concluídas. Depois de uma implantação com dados novos, não remover tabelas ou colunas de auditoria para “voltar”: preservar evidências, pausar a integração, analisar as transações e preparar correção progressiva ou restauração aprovada do backup. Nenhum script de rollback destrutivo é incluído.

Pendências de negócio devem bloquear a liberação, não os registros de evidência. Recomendações de contrato e operação, junto às dúvidas ao tribunal, continuam no [diagnóstico](DIAGNOSTICO.md).

## Como validar em ambiente descartável

Com PostgreSQL 16+ e `psql`, em um banco **novo e descartável**, executar na raiz do repositório:

```powershell
psql -X -v ON_ERROR_STOP=1 -d bzr_case_teste -f schema.sql
psql -X -v ON_ERROR_STOP=1 -d bzr_case_teste -f sql/00_diagnostico_legado.sql
psql -X -v ON_ERROR_STOP=1 -d bzr_case_teste -f sql/01_expandir_auditoria.sql
psql -X -v ON_ERROR_STOP=1 -d bzr_case_teste -f sql/02_restricoes_pos_saneamento.sql
psql -X -v ON_ERROR_STOP=1 -d bzr_case_teste -f sql/testes/restricoes.sql
```

Alternativa opcional para quem tem Node.js, sem serviço de banco ou Docker:

```powershell
npm.cmd install --prefix "$env:TEMP/BZRGroup-sql-validation" --no-audit --no-fund --ignore-scripts @electric-sql/pglite@0.6.0
node sql/testes/validar.mjs "$env:TEMP/BZRGroup-sql-validation"
```

O PGlite fica fora do repositório e não integra as dependências Python. O validador roda as restrições em memória e mais três cenários de migração: legado sem proveniência, identidade repetida e cadastro inválido. Ele verifica que a fase 02 falha e que linhas/nulabilidade anteriores são preservadas, inclusive quando a falha acontece depois das primeiras alterações da fase.

**Verificação realizada:** PostgreSQL 19.0 embarcado em PGlite 0.6.0, com execução dos scripts e dos cenários acima. A sintaxe foi escrita para PostgreSQL 16+, mas não foi executada localmente na versão 16 nem em um servidor externo. Concorrência entre conexões, permissões operacionais, duração de bloqueios e recuperação de um banco real ainda precisam de homologação. O Docker instalado estava sem daemon ativo; não foi iniciado nem configurado.

## Referências técnicas consultadas

- [PostgreSQL 16: constraints](https://www.postgresql.org/docs/16/ddl-constraints.html): CHECK, NOT NULL, UNIQUE e FK.
- [PostgreSQL 16: ALTER TABLE](https://www.postgresql.org/docs/16/sql-altertable.html): alterações, validação e bloqueios.
- [PostgreSQL: tipos numéricos](https://www.postgresql.org/docs/current/datatype-numeric.html): precisão, arredondamento e valores especiais.
- [PGlite: execução em memória](https://pglite.dev/docs/): ambiente usado exclusivamente na validação SQL.
