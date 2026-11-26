# Conferência da entrega

## Requisitos do enunciado

| Requisito | Onde conferir | Situação |
|---|---|---|
| Diagnóstico com evidência, impacto, causa/consequência e prioridade | `docs/DIAGNOSTICO.md` | Nove achados documentados |
| Programa Python 3.10+ que lê os arquivos recebidos | `precatorios/`, `pyproject.toml` | Executável por `python -m precatorios` |
| Base e relatório de correções, descartes e dúvidas | `saidas/resultado.json`, `saidas/relatorio.md` após executar | Origem, decisões e campos conflitantes preservados |
| Preservação dos originais | `docs/entradas.sha256.json`, `.gitattributes` | Oito hashes; checkout sem conversão das entradas |
| Prevenção no processo, script e banco | `docs/DIAGNOSTICO.md`, `docs/PREVENCAO_SQL.md`, `sql/` | Propostas com hipóteses e ordem de aplicação |
| Dúvidas antes de produção | `docs/DIAGNOSTICO.md` | Doze perguntas registradas |
| Testes para regras arriscadas | `tests/`, `sql/testes/` | Casos de dinheiro, identidade, datas, origem, reexecução e rollback |
| README com execução e uso de IA | `README.md` | Instruções na raiz |
| Histórico Git | `git log --oneline` | Commits separados por etapa, sem reconstrução artificial do histórico |
| Preparação para conversa técnica | `docs/APRESENTACAO.md` | Roteiro, demonstração e perguntas |

O diagnóstico contém as propostas resumidas e as dúvidas no mesmo Markdown, como solicitado. A documentação SQL detalhada complementa esse arquivo.

## Verificação de reprodução

Foi criado um clone independente do repositório local com `core.autocrlf=true`, simulando checkout Windows. Sem ambiente virtual, ferramentas PDF ou dependências do diretório de desenvolvimento, foram verificados:

- Python 3.12.3: 22 testes executados, 21 aprovados e um ignorado porque o Windows não permitiu criar link simbólico. A comparação de destinos resolvidos passou em teste separado.
- Oito entradas com hashes idênticos ao manifesto.
- Duas execuções da CLI com código `2` e bytes de saída idênticos.
- Seis processos, seis eventos aceitos, seis ocorrências de eventos pendentes e uma duplicata descartada logicamente.
- Arquivos originais intactos após executar; `git status --porcelain` vazio no clone.

A revisão revelou que `core.autocrlf=true` convertia quebras de linha de quatro originais durante o checkout. A regra `-text` em `.gitattributes` corrigiu a divergência sem editar os arquivos recebidos; a verificação foi repetida no clone.

O SQL também tem um validador independente e opcional em `sql/testes/validar.mjs`, descrito na documentação de prevenção. Ele utiliza PGlite 0.6.0/PostgreSQL 19 em memória; não é dependência do programa Python. A versão mínima declarada do Python e a compatibilidade SQL com PostgreSQL 16 ainda precisam de uma matriz adicional de ambientes para homologação nessas versões exatas.

## Cuidados ao interpretar os resultados

- O código `2` indica uma execução concluída com pendências; `1` indica falha de entrada/operação; `0` indica ausência de pendências.
- `saldo_definitivo` permanece nulo. O subtotal parcial não representa histórico completo nem saldo líquido de estornos.
- Em erro, os arquivos de uma execução anterior podem continuar presentes. Conferir o código de saída e os hashes antes de usar os resultados.
- Cada arquivo de saída é substituído atomicamente, mas os dois não formam uma transação conjunta; `resultado.json`, publicado por último, é a referência. Usar uma execução por pasta de saída.
- Campos conflitantes não recebem um vencedor silencioso; metadados de origem e versões permanecem disponíveis.
- `JSONB` e objetos JSON decodificados não substituem os bytes exatos das evidências arquivadas.

## Distribuição e limites

A entrega pode ser o repositório publicado no GitHub ou um ZIP com a pasta `.git`, conforme o enunciado. O pacote local `saidas/bzr-group-case-python-junior.zip` é preparado a partir de um clone do commit final, com os arquivos versionados e o histórico Git. Ambiente virtual, caches, ferramentas temporárias e saídas reproduzíveis ficam fora do pacote. Após extrair, executar os comandos do README para gerar o relatório.

O GitHub foi consultado durante esta revisão e ainda não tinha referências publicadas. A preparação local e o ZIP não publicam o conteúdo. A branch de trabalho é `feat/limpeza-auditavel`; integração na `main` e envio ao GitHub permanecem ações separadas.

Regras pendentes de confirmação, persistência no banco e homologação em ambiente real continuam descritas nos documentos técnicos. A entrega atende ao exercício local; não é uma declaração de prontidão para produção.
