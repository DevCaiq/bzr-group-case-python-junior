# Diagnóstico inicial, regras propostas e dúvidas

## Escopo e método

Leitura integral das entradas locais em 26/11/2026, sem alterá-las. Ver [inventário](INVENTARIO.md) para contagens, formatos e integridade. As referências abaixo são caminhos relativos à raiz e linhas físicas. Severidade considera potencial de distorcer valores financeiros, atribuir dívidas incorretamente ou priorizar a carteira de forma errada; não mede perdas comprovadas.

Não há código do importador, logs, conteúdo do banco ou snapshots anteriores. Portanto, o fluxo descrito permite identificar riscos de processo, mas não provar quais operações aconteceram no sistema. As regras de prazo abaixo são as do exercício, sem afirmar sua validade jurídica atual.

## Achados em ordem de gravidade

### 1. Crítico — reprocessamento sem garantia de unicidade e eventos com versões

**Evidência:** `ENUNCIADO.md:15–16` descreve arquivos com janela de sete dias e reexecução após falha. Em `dados/pagamentos.json:10–17` e `26–33`, `ev-002` é repetido com todos os campos idênticos, incluindo valor de R$ 2.500,50. Em `2–9`, `ev-001` tem R$ 15.000,00 e atualização em 10/03; em `66–73`, o mesmo ID tem R$ 15.500,00 e atualização em 11/03. `schema.sql:11` não declara unicidade de `evento_id`; `:15` guarda criação, mas não a versão de origem.

**Impacto:** somar as duas cópias de `ev-002` acrescenta indevidamente R$ 2.500,50. Somar as duas versões de `ev-001` gera R$ 30.500,00; se a versão posterior substituir a anterior, o valor correto desse evento seria R$ 15.500,00, com excesso de R$ 15.000,00. Essa semântica ainda precisa ser confirmada. Uma janela móvel também permite repetição entre arquivos, mesmo sem falha.

**Relação causal:** ausência de controle de identidade/versão e reprocessamento aditivo são causas potenciais; saldo inflado é consequência. O banco permite IDs repetidos, mas não temos suas linhas para provar duplicação persistida.

**Tratamento proposto:** consolidar cópias idênticas com rastreabilidade; separar versões divergentes. Não selecionar automaticamente a última versão só porque há um timestamp. Confirmar escopo de unicidade e semântica de atualização.

### 2. Alto — estorno diverge do contrato e pode inverter o saldo

**Evidência:** `DOCUMENTACAO_TRIBUNAL.md:15` diz que o tipo é sempre `pagamento`. `dados/pagamentos.json:58–65` contém `ev-007`, tipo `estorno`, valor positivo de R$ 5.000,00, no mesmo processo de `ev-006` (`:50–57`), um pagamento de R$ 5.000,00. `schema.sql:12–13` aceita estorno e exige magnitude positiva.

**Impacto:** sob a convenção de subtrair estornos, o líquido desses dois eventos é zero. Somar os dois como pagamentos produziria R$ 10.000,00; ignorar o estorno deixaria R$ 5.000,00. São cenários, não comportamento observado do importador. Não há referência explícita ligando o estorno ao pagamento original.

**Relação causal:** contrato incompleto e fluxo descrito como soma são causas potenciais; saldo incorreto ou evento perdido são consequências.

**Tratamento proposto:** representar tipo e magnitude separadamente; confirmar a convenção de saldo e necessidade de vínculo ao evento estornado. Não presumir vínculo apenas porque os valores coincidem.

### 3. Alto — valor e ente devedor divergem entre as fontes

**Evidência:** para `0023456-21.2020.8.26.0053`, `dados/tribunal.csv:3` informa R$ 30.000,00; `dados/hub.csv:3`, com processo sem máscara, informa R$ 31.000,00. Para `0045678-43.2021.5.02.0011`, `dados/tribunal.csv:5` informa `União`; `dados/hub.csv:5` informa `Município de Santos`.

**Impacto:** diferença de R$ 1.000,00 no valor de face; o ente divergente pode atribuir a dívida ao devedor errado e distorcer relatórios de exposição. Não há informação suficiente para decidir qual fonte está correta.

**Relação causal:** divergências cadastrais comprovadas; a origem do erro é desconhecida. Comparação literal de processos pode impedir que elas sejam percebidas.

**Tratamento proposto:** vincular por chave normalizada e emitir conflito com ambos os valores, sem sobrescrever ente ou valor automaticamente.

### 4. Alto — prazo incorreto e fuso sem regra explícita

**Evidência:** a regra em `ENUNCIADO.md:11` inclui 2 de abril no primeiro intervalo. `dados/hub.csv:2` tem apresentação em `2025-04-02` e prazo `2027-12-31`; pela regra do case, seria `2026-12-31`. A data é corroborada em `dados/apresentacoes.json:4`.

Além disso, `dados/apresentacoes.json:16` contém `2025-04-02T23:30:00-03:00` (3 de abril em UTC); `:20` contém `2025-04-03T01:00:00Z` (2 de abril se convertido para UTC−03:00). O Hub reproduz essas apresentações em `:5–6`, com prazos distintos.

**Impacto:** o erro comprovado posterga a prioridade em um ano. No caso UTC, o resultado depende do fuso adotado: 31/12/2026 sob UTC−03:00 ou 31/12/2027 pela data UTC. Não classificar esse segundo caso como erro definitivo antes de confirmar a regra temporal.

**Relação causal:** prazo incorreto é consequência comprovada; erro de fronteira é hipótese de causa. Fuso indefinido é uma lacuna de especificação que pode produzir novos erros.

**Tratamento proposto:** para datas sem hora, aplicar o corte inclusivo de 2 de abril. Preservar os timestamps completos e deixar resultados dependentes de fuso pendentes de confirmação. Não converter datas simples artificialmente para UTC.

### 5. Alto — eventos sem dados suficientes e descarte silencioso

**Evidência:** `ev-004` tem valor nulo (`dados/pagamentos.json:35–40`); `ev-009` tem valor `-200` e tipo `pagamento` (`:83–88`); `ev-010` tem processo vazio e valor de R$ 750,00 (`:91–96`). O valor negativo conflita com `schema.sql:13`; processo vazio não permite identificar com segurança o precatório. `ENUNCIADO.md:19` descreve falhas ignoradas sem aviso.

**Impacto:** registros podem ser perdidos, rejeitados ou associados incorretamente. O valor de `ev-004` é desconhecido; não é possível quantificar sua perda. O negativo não pode ser convertido para positivo ou estorno sem autorização de negócio.

**Relação causal:** entradas inválidas são causas imediatas de rejeição; silêncio operacional é causa da falta de visibilidade. O motivo original de cada dado inválido não foi fornecido.

**Tratamento proposto:** quarentena com conteúdo original, motivo e localização. Não preencher valor nulo com zero nem inferir processo por posição ou proximidade. Resumo de execução deve informar todos os rejeitados.

### 6. Alto — carteiras não têm a mesma cobertura

**Evidência:** `0067890-65.2016.8.26.0053` aparece no tribunal (`dados/tribunal.csv:6`, R$ 7.000,00), apresentações (`dados/apresentacoes.json:23–24`) e pagamento `ev-011` (`dados/pagamentos.json:99–104`, R$ 4.000,00), mas não no Hub. `0056789-54.2017.4.03.6100` aparece no Hub (`:6`, R$ 22.000,00), apresentações (`:19–20`) e `ev-009`, mas não no tribunal.

**Impacto:** comparar totais dos CSVs diretamente mistura diferenças de cobertura com divergências de valor. O pagamento de um processo ausente do Hub pode falhar se o cadastro do banco tiver a mesma ausência; não temos o banco para confirmar isso.

**Relação causal:** cobertura diferente é um fato; exclusão, filtro, desatualização ou cadastro faltante são hipóteses. Uma associação órfã no banco não está comprovada.

**Tratamento proposto:** reconciliação por união das chaves, informando presença por fonte; não excluir exclusivos nem criar cadastros de produção sem confirmar a completude das listas.

### 7. Médio — formatos reais contradizem a documentação

**Evidência:** `DOCUMENTACAO_TRIBUNAL.md:20,26` declara UTF-8, vírgula e decimal com ponto; `dados/tribunal.csv:1–6` usa ponto e vírgula, decimal brasileiro e bytes incompatíveis com UTF-8. Em `dados/pagamentos.json:13–14,29–30`, o valor é texto `2.500,50` e a data é `10/04/2025`, contra os tipos e formatos documentados em `DOCUMENTACAO_TRIBUNAL.md:13–14`.

**Impacto:** leitura pelo contrato pode falhar, gerar colunas incorretas ou perder eventos. Datas brasileiras tratadas como mês/dia podem alterar o dia do pagamento. Aqui o contexto permite propor dia/mês, mas a exceção precisa constar do contrato.

**Relação causal:** divergência entre contrato e arquivo é causa de falha de integração; perda silenciosa depende do mecanismo descrito no achado 5. A passagem pelo Excel é um risco descrito, não uma origem comprovada dessas alterações.

**Tratamento proposto:** perfil explícito de leitura por arquivo, decodificação estrita e registro das exceções. Valores monetários com `Decimal`, sem arredondamento silencioso. Atualizar o contrato após confirmar os formatos.

### 8. Médio — comparação literal e representação do processo são incompatíveis

**Evidência:** `dados/hub.csv:3` e `dados/pagamentos.json:44` contêm os 20 dígitos sem pontuação; o tribunal usa a máscara de 25 caracteres. Em `dados/hub.csv:2`, `MUNICIPIO DE SAO PAULO` difere em caixa e acentos de `Município de São Paulo` em `dados/tribunal.csv:2`. `ENUNCIADO.md:17` descreve comparação literal. `schema.sql:3` define `CHAR(20)`, compatível em tamanho com a forma compacta, mas não com a máscara documentada.

**Impacto:** falsos não encontrados, falhas ao inserir a forma mascarada e dificuldade para detectar conflitos reais. Não há prova de truncamento pelo banco ou de perda de zeros nos arquivos atuais.

**Relação causal:** falta de representação canônica e comparação literal são causas potenciais; não correspondências são consequências.

**Tratamento proposto:** chave canônica de 20 dígitos, mantendo a representação original. Aceitar apenas formatos explicitamente suportados; não remover caracteres arbitrários nem completar zeros por adivinhação. Normalizar nomes apenas para comparação auxiliar; não fundir devedores por nome normalizado. Confirmar se o case espera validação do dígito verificador, pois os processos são fictícios.

### 9. Médio — fontes e modelo não cobrem todo o fluxo descrito

**Evidência:** `DOCUMENTACAO_TRIBUNAL.md` descreve apenas pagamentos e cadastro do tribunal; não explica `hub.csv` nem `apresentacoes.json`, semântica de estorno ou resolução de versões. `schema.sql:1–16` não contém apresentação, prazo, versão de origem, lote ou rastreabilidade da importação.

**Impacto:** não é possível reproduzir integralmente a lógica do sistema ou decidir a autoridade de cada fonte. Sem versão de origem, uma migração que apenas adicione unicidade não resolve quais eventos históricos devem sobreviver.

**Relação causal:** lacunas de contrato e modelo alimentam os achados anteriores. Ausência no esquema fornecido não prova ausência em outros componentes não enviados.

**Tratamento proposto:** documentar responsabilidades das fontes e modelo de auditoria antes das mudanças SQL. Não alterar o esquema original do case.

## Regras propostas para a próxima etapa

| Tema | Tratamento seguro / provisório | Pendente de confirmação |
|---|---|---|
| Entradas | Ler sem alterar; conferir hashes antes/depois; saídas separadas | — |
| Leitura | Perfis explícitos, erros de codificação visíveis | Codificação oficial e formatos aceitos |
| Processo | Texto; máscara conhecida ou 20 dígitos; preservar original | Validação do dígito verificador no conjunto fictício |
| Dinheiro | `Decimal`; conversões explícitas e rastreadas; inválidos em quarentena | Regras para sinais, precisão extra e valores de face excepcionais |
| Duplicata idêntica | Uma representação lógica; manter referências de todas as ocorrências | Escopo de unicidade de `evento_id` |
| Versões divergentes | Manter alternativas em pendência; não somar nem escolher silenciosamente | Se a versão mais recente substitui a anterior; empates; eventos fora de ordem |
| Estorno | Preservar tipo e magnitude; evitar cálculo definitivo sem convenção | Sinal e vínculo com pagamento; estornos parciais |
| Prazo | Regra do case: até 02/04 inclusive → 31/12 do ano +1; depois → ano +2 | Fuso de negócio e significado do horário de apresentação |
| Conciliação | União das chaves, presença por fonte, comparação campo a campo | Fonte autoritativa por campo e escopo de cada lista |
| Pendências | Relatório com valor original, origem, motivo e bloqueio de consolidação | Responsável e prazo de resolução operacional |

Não gerar um saldo definitivo que esconda eventos financeiros pendentes. Se a próxima implementação produzir subtotais dos eventos aceitos, deverá identificá-los como parciais e informar a cobertura e os bloqueios por processo. A igualdade entre duas execuções com as mesmas entradas deve ser verificável; datas de execução não devem afetar o conteúdo de negócio.

## Prevenção proposta

O [roteiro de prevenção SQL](PREVENCAO_SQL.md) detalha as hipóteses, os três scripts de diagnóstico/alteração, o saneamento prévio do legado e os testes executados. As mudanças foram validadas em PostgreSQL embarcado descartável, sem aplicação em servidor externo. O importador Python continua local, sem persistência no banco.

- **Processo:** preservar anexos brutos, registrar lote/hash/recebimento e remover a edição manual dos originais; conciliar com mesma data de corte e escopo; encaminhar pendências a uma fila com responsável.
- **Importador:** validação explícita, idempotência por identidade e versão confirmadas, transação que evite estados parciais, relatório de aceitos/repetidos/rejeitados/pendentes e alerta de falhas. Reexecução e chegada fora de ordem precisam ser testadas.
- **Banco:** representação canônica do processo, identidade do evento segundo seu escopo real, versão de origem, histórico e vínculo de lote. O SQL em `sql/` propõe campos de apresentação, auditoria e consistência. Antes de unicidade, reconciliar duplicatas existentes sem descartar histórico. A chave `(fonte, evento_id)` é uma hipótese explícita que exige confirmação antes da fase de restrições.
- **Contrato:** versionar leiautes e documentar codificação, separadores, decimais, datas, fusos, estornos, correções e completude das listas. Monitorar divergências entre contrato e entradas reais.

## Perguntas antes de produção

1. `evento_id` é único globalmente, por tribunal ou por processo? Pode ser reutilizado?
2. Um evento com o mesmo ID e timestamp posterior substitui integralmente o anterior? Como resolver empate, cancelamento e eventos atrasados?
3. O estorno sempre subtrai uma magnitude positiva? Há vínculo com o pagamento original, estorno parcial ou múltiplos estornos? O que significa o pagamento negativo `ev-009`?
4. Qual o valor correto de `ev-004` e a qual processo pertence `ev-010`? Há fonte para recuperar esses campos?
5. Qual fonte prevalece para valor de face, ente e apresentação? Como resolver as duas divergências cadastrais apontadas?
6. Tribunal e Hub representam a mesma carteira e data de corte? Por que cada um tem um processo exclusivo? É permitido cadastrar a partir da lista do tribunal?
7. Qual é a origem e o contrato de `apresentacoes.json`? O timestamp representa protocolo, gravação ou outra operação? Qual fuso determina a data de apresentação? Como interpretar datas sem horário?
8. O formato oficial do CSV é o descrito ou o recebido? Valores e datas brasileiros são aceitos em JSON? Houve transformação no Excel?
9. Os números fictícios devem passar por validação completa dos dígitos verificadores CNJ ou apenas por formato?
10. Onde está implementado o cálculo de prazo e qual regra deve ser confirmada para produção? Há exceções além da regra simplificada do case?
11. Há histórico completo de eventos e logs de importação? A janela de sete dias não é suficiente, por si só, para reconstruir um total histórico pago.
12. Quem resolve a quarentena, recebe alertas e autoriza uma correção financeira ou cadastral? Como serão feitas revisão e reversão da carga?

## Critérios para iniciar a implementação

Há evidência suficiente para desenvolver leitores, validações e relatórios sem inventar dados. As regras dependentes de confirmação devem permanecer configuradas/documentadas como hipóteses ou resultar em pendência explícita.

Na primeira implementação, os leitores e a CLI geram uma base auditável com campos conflitantes nulos e eventos pendentes separados dos aceitos. Os testes cobrem valores brasileiros, zeros, duplicatas, versões, estornos, eventos inválidos, cobertura, corte de prazo, fuso pendente, reexecução e integridade. Dos 13 registros de eventos, seis são aceitos, seis ficam pendentes e uma cópia idêntica é descartada logicamente; o subtotal parcial aceito é R$ 23.700,50. Isso não resolve um saldo histórico ou líquido nem autoriza carga em produção. A entrega SQL complementar foi validada em ambiente embarcado; integração com o importador, regras ainda pendentes e homologação no banco real continuam fora da implementação local.
