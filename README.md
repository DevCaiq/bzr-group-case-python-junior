# BZR Group — Case Python Júnior

Investigação e limpeza de dados de precatórios para o processo seletivo da BZR Group.
Requisitos: [ENUNCIADO.md](ENUNCIADO.md).

## Estado atual

Diagnóstico, primeira versão da limpeza e propostas SQL de prevenção concluídos. A validação das hipóteses com a operação e a homologação em banco real continuam pendentes.

- [Inventário e integridade das entradas](docs/INVENTARIO.md)
- [Diagnóstico, regras propostas, prevenção e dúvidas](docs/DIAGNOSTICO.md)
- [Proposta SQL e roteiro de saneamento do legado](docs/PREVENCAO_SQL.md)

Os arquivos em `dados/`, o esquema SQL e os enunciados são entradas originais e não devem ser editados. As saídas são gravadas em `saidas/`, fora do versionamento.

## Ambiente

Python 3.10 ou superior (verificado localmente com Python 3.12.3). Apenas biblioteca padrão; não é necessário instalar pacotes. No PowerShell, na raiz do repositório:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m precatorios --entrada dados --saida saidas
```

Também é possível usar diretamente `python -m precatorios` e `python -m unittest discover -s tests -v`.

A suíte tem 22 testes: na verificação local, 21 passaram e um teste de integração com link simbólico foi ignorado porque o Windows não permitiu criar o link. A regra de bloqueio por caminhos resolvidos também tem um teste direto, que passou.

## Resultados e códigos de saída

- `saidas/resultado.json`: base dos seis processos, versões por fonte, eventos aceitos, todos os eventos recebidos com situação, ocorrências de auditoria e hashes das entradas.
- `saidas/relatorio.md`: resumo legível, decisões e referências de arquivo/linha/registro.

Valores monetários são textos decimais na saída JSON, evitando perda de centavos. Cada registro mantém o original decodificado e sua localização; números JSON fracionários originais também são representados como texto na auditoria. Os bytes exatos permanecem nas entradas identificadas pelos hashes.

Código de saída `0`: execução sem pendências; `2`: execução concluída com pendências; `1`: falha operacional ou entrada estruturalmente inválida. Nos dados do case, o resultado esperado é **2**, com 13 ocorrências de eventos: seis aceitas, seis pendentes e uma cópia idêntica descartada. O descarte é lógico; conteúdo e origem são preservados.

Duplicatas com todos os campos idênticos são consolidadas. Versões divergentes, estornos e campos inválidos ficam pendentes; nenhuma versão posterior é escolhida automaticamente. O prazo de datas simples usa a regra do case; apresentações com horário ficam pendentes enquanto o fuso de negócio não for confirmado. Conflitos de valor de face ou ente não recebem vencedor; campos consolidados conflitantes ficam nulos. Rótulos equivalentes de ente são usados apenas para exibição, com as fontes preservadas.

O subtotal de pagamentos aceitos é **parcial**, referente aos arquivos recebidos; não representa saldo histórico ou líquido. `saldo_definitivo` permanece nulo. O escopo real de unicidade dos eventos e a validação de dígitos verificadores CNJ continuam pendentes de confirmação.

Reexecutar com as mesmas entradas gera os mesmos bytes de saída e não acumula pagamentos. A saída não pode coincidir, conter ou ficar dentro da pasta de entrada. Falhas de validação da entrada preservam resultados anteriores; verifique o código de saída e os hashes para não confundir uma saída antiga com uma nova execução. Cada arquivo de saída é substituído atomicamente, mas os dois arquivos não formam uma transação conjunta; `resultado.json`, publicado por último, é a referência. Não executar dois processos simultâneos na mesma pasta de saída.

## Integridade

Para conferir os arquivos contra o manifesto de integridade:

```powershell
python -c "import hashlib,json,pathlib; m=json.loads(pathlib.Path('docs/entradas.sha256.json').read_text(encoding='utf-8')); divergentes=[p for p,h in m.items() if hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()!=h]; print('Arquivos divergentes:', divergentes); raise SystemExit(bool(divergentes))"
```

Execute os comandos na raiz do repositório. A verificação deve informar `Arquivos divergentes: []`.

## Uso de IA e conferência

Foi utilizado Codex para inspecionar as entradas, elaborar o diagnóstico, implementar a limpeza e propor o SQL de prevenção. A conferência incluiu leitura dos arquivos, referências de linhas, cálculos com `Decimal`, testes de regras e integração pela CLI, comparação dos bytes de duas execuções e hashes SHA-256 dos originais. As expectativas dos testes usam casos e valores conferidos independentemente, incluindo R$ 23.700,50 como subtotal parcial dos eventos aceitos. O SQL foi executado em PostgreSQL embarcado descartável via PGlite, incluindo rejeição de duplicatas e bloqueio de migração com legado incompleto; o roteiro está na documentação de prevenção. As hipóteses de versão de evento, autoridade das fontes e fuso continuam explicitamente pendentes. Não houve carga em servidor externo ou produção.

O PDF foi renderizado com ferramentas temporárias locais, excluídas pelo `.gitignore`; elas não são dependências do projeto. O diagnóstico usa o enunciado e os dados fornecidos, sem validação jurídica externa.
