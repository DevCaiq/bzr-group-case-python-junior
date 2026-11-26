# Roteiro para a conversa técnica

Material de preparação: adapte a explicação ao seu entendimento e pratique executar o projeto. As conclusões se referem aos arquivos fictícios fornecidos, sem acesso ao banco ou ao importador de produção.

## Demonstração em aproximadamente sete minutos

### 1. Problema e método — um minuto

O objetivo foi investigar divergências entre tribunal e Hub e construir uma limpeza rastreável. As entradas foram preservadas e identificadas por hashes. A análise separa evidência, hipótese e decisão de negócio pendente.

Abra `docs/DIAGNOSTICO.md`. Mostre que cada achado tem origem, impacto e relação causal. Explique que o fluxo relatado sugere riscos, mas não prova quais lançamentos ocorreram no banco.

### 2. Três evidências — dois minutos

- **Repetição e versão são situações diferentes.** `ev-002` aparece duas vezes com todos os campos idênticos: uma cópia é descartada logicamente. `ev-001` tem duas versões, de R$ 15.000,00 e R$ 15.500,00: ambas ficam pendentes até confirmar a semântica de atualização.
- **Diferença de carteira e diferença de valor precisam ser separadas.** O total de face do Hub supera o do tribunal em R$ 16.000,00: R$ 22.000,00 de um processo exclusivo, menos R$ 7.000,00 de outro exclusivo, mais R$ 1.000,00 em um processo comum. Esse número não é diferença de saldo pago.
- **A fronteira de data muda a prioridade.** Para apresentação em 02/04/2025, o prazo do exercício é 31/12/2026; o Hub registra 31/12/2027. Apresentações com horário permanecem pendentes porque o fuso de negócio não foi informado.

As linhas exatas dos registros estão no diagnóstico; os valores originais e suas versões também aparecem no JSON gerado.

### 3. Executar e explicar a saída — dois minutos

Na raiz do repositório, com Python 3.10 ou superior:

```powershell
python -m unittest discover -s tests -v
python -m precatorios --entrada dados --saida saidas
$LASTEXITCODE
```

O código esperado da limpeza é `2`: conclusão com pendências. Abra `saidas/relatorio.md` e `saidas/resultado.json`.

| Resultado | Significado |
|---|---|
| 6 processos | União dos processos dos cadastros/apresentações |
| 13 registros de eventos | Todos permanecem contabilizados |
| 6 eventos aceitos | `ev-002`, `ev-003`, `ev-005`, `ev-006`, `ev-008`, `ev-011` |
| 6 ocorrências pendentes | Duas versões de `ev-001`, mais `ev-004`, `ev-007`, `ev-009` e `ev-010` |
| 1 cópia descartada | Segunda ocorrência idêntica de `ev-002`, com origem preservada |
| R$ 23.700,50 | Subtotal parcial dos eventos aceitos, sem resolver estorno ou histórico |
| 11 ocorrências de pendência no relatório | Incluem questões de cadastro/prazo e de eventos; não equivalem à quantidade de eventos pendentes |

Explique por que `ev-006` pode ser um pagamento validado enquanto o possível estorno está pendente: o subtotal é apenas dos pagamentos aceitos e `saldo_definitivo` continua nulo. Nenhum saldo líquido é inferido.

### 4. Prevenção e limites — dois minutos

Abra `docs/PREVENCAO_SQL.md`. Apresente a ordem: diagnosticar o legado, acrescentar auditoria, recuperar proveniência/revisar conflitos e só depois impor restrições.

A chave `(fonte, evento_id)` depende da confirmação do tribunal. O SQL arquiva originais, registra alterações e impede identidades financeiras repetidas dentro dessa hipótese. A fase final aborta com legado sem origem ou duplicado. A CLI atual não faz carga no banco.

Os testes SQL foram executados em PostgreSQL embarcado, sem homologação de concorrência ou permissões em servidor real. As regras jurídicas de produção, o fuso e a autoridade entre fontes precisam de confirmação.

## Perguntas para ensaiar

| Pergunta | Ponto técnico para explicar |
|---|---|
| Por que `Decimal`? | Preservar centavos e rejeitar arredondamento não autorizado; números JSON são lidos sem passar por `float` |
| Por que biblioteca padrão? | O volume é pequeno; `csv`, `json`, `decimal`, `argparse` e `unittest` atendem ao escopo com execução simples |
| Por que manter processo como texto? | Preservar zeros e padronizar máscara; somente formatos reconhecidos são aceitos |
| A repetição é idempotente? | A CLI reprocessa arquivos para gerar o mesmo conteúdo, sem acumular pagamentos; o SQL propõe controle entre lotes para um futuro importador |
| Por que o tribunal não vence todo conflito? | A autoridade por campo não foi documentada; preservar alternativas evita uma correção sem evidência |
| Como você usou IA? | Codex auxiliou análise, código, SQL e revisão; a conferência incluiu testes reais, valores esperados independentes, hashes e execução em clone limpo |
| O que falta para produção? | Respostas às dúvidas, integração persistente, histórico completo, revisão das pendências e homologação operacional |

## Preparação para alteração ao vivo

Localize as regras em `precatorios/regras.py`, o agrupamento/reconciliação em `precatorios/limpeza.py`, a leitura com origem em `precatorios/arquivos.py` e a CLI em `precatorios/__main__.py`.

Se pedirem uma regra nova, confirme seu significado e acrescente um exemplo de entrada/saída ao teste correspondente antes da mudança. Para fuso, cubra horários dos dois lados do corte; para atualização de evento, cubra versão nova, antiga, repetida e empate. Execute o teste específico e a suíte completa. Explique a mudança e seu efeito sobre as pendências.
