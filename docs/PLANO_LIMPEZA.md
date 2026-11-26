# Plano de implementação — primeira limpeza auditável

Especificação: `docs/DIAGNOSTICO.md`, seção de regras propostas, e sequência aprovada na conversa. Execução local, sem publicação nem mudanças no banco. Python >=3.10; biblioteca padrão; originais preservados. Implementação na branch `feat/limpeza-auditavel`, na pasta compartilhada para manter os arquivos acessíveis no IDE.

## Arquitetura e contratos

- `precatorios/regras.py`: `processo(str) -> str`, `dinheiro(object) -> Decimal`, `data_pagamento(str) -> str`, `prazo(str) -> str`. Erros de validação geram `ValueError`. Datas com hora não têm prazo automático enquanto o fuso não for confirmado.
- `precatorios/arquivos.py`: `ler_entradas(Path) -> (dict, dict)`: registros com origem (arquivo, linha, índice), dados originais e hashes SHA-256; falhas estruturais interrompem a execução sem gerar base parcial. Perfis explícitos por arquivo.
- `precatorios/limpeza.py`: `limpar(Path) -> dict`: resultado determinístico com base por processo, eventos aceitos, decisões e resumo; duplicatas idênticas consolidadas, versões conflitantes e estornos pendentes; sem saldo definitivo.
- `precatorios/__main__.py`: CLI `python -m precatorios --entrada dados --saida saidas`. Grava `resultado.json` e `relatorio.md`; não permite saída que possa sobrescrever as entradas. Falhas de entrada retornam 1, conclusão com pendências retorna 2, sem pendências retorna 0.
- `tests/`: testes reais, sem banco, rede ou mocks. `pyproject.toml`: metadados do projeto. README com execução, limitações e uso de IA.

## Etapas e verificações

- [x] 1. Escrever testes de regras: centavos exatos, valores inválidos, processo com zeros, formato desconhecido, datas inválidas, corte inclusivo e fuso pendente. Executar antes da implementação e observar falhas. Implementar regras e executar novamente.
- [x] 2. Escrever testes de leitura e fluxo completo: CSV real, metadados de origem, todos os registros contabilizados, duplicatas e versões, estornos, conflito cadastral, cobertura e prazo. Testar inválidos estruturais, duplicidade de chaves JSON, cadastros repetidos e evento repetido com uma versão inválida. Implementar leitores e limpeza após o vermelho.
- [x] 3. Escrever testes da CLI: reexecução determinística, preservação de originais, caminho de saída inseguro, entrada ausente e códigos de saída. Implementar exportação após o vermelho; documentar os comandos reais.
- [x] 4. Executar a suíte completa, a CLI duas vezes e o manifesto de integridade. Revisar o diff e registrar commits por entrega. Não fazer push.

## Riscos que os testes devem cobrir

Valor nulo/negativo/não finito; formato monetário ambíguo; processo malformado; JSON estruturalmente inválido; versão inválida que não pode liberar outra versão do mesmo evento; ordem de arquivo sem autoridade de negócio; ausência de processo no cadastro; nomes semelhantes que não podem fundir entes; saída sobreposta à entrada; falha antes da publicação das saídas.

## Registro de execução

- Base: nenhuma implementação/teste existente; `unittest discover` executou zero testes.
- Decisão: nenhum fuso ou regra de substituição de eventos é presumido. Estornos ficam em pendência. A validação de CNJ é apenas de formato, conforme diagnóstico.
- Decisão: saída de processo preserva versões de cada fonte; campos conflitantes não ganham um vencedor. Totais de face permanecem por fonte e não viram saldo.

- Etapas 1 a 4 concluídas: falhas iniciais observadas antes das implementações; suíte final com 22 testes, 21 aprovados e 1 ignorado por ausência de permissão para criar links simbólicos no Windows. A comparação de destinos resolvidos foi testada diretamente.
- Revisão independente: dois achados corrigidos (linha física CSV e sobreposição por destinos reais); correções conferidas pelo revisor.
- Execução real repetida: seis processos, seis eventos aceitos, seis ocorrências de eventos pendentes, uma duplicata descartada; 11 ocorrências de pendência no relatório. Saídas idênticas e oito hashes originais preservados.
- Limitação da primeira etapa: substituição atômica por arquivo, sem transação conjunta dos dois artefatos; JSON publicado por último. Na conclusão da limpeza ainda não havia SQL de prevenção; ele foi acrescentado e validado em ambiente embarcado na etapa posterior. A CLI permanece sem conexão ao banco, push ou interpretação automática de versões/estornos/fuso.
