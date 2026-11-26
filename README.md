# BZR Group — Case Python Júnior

Investigação e limpeza de dados de precatórios para o processo seletivo da BZR Group.
Requisitos: [ENUNCIADO.md](ENUNCIADO.md).

## Estado atual

Diagnóstico, primeira versão da limpeza e propostas SQL de prevenção concluídos. A validação das hipóteses com a operação e a homologação em banco real continuam pendentes.

- [Inventário e integridade das entradas](docs/INVENTARIO.md)
- [Diagnóstico, regras propostas, prevenção e dúvidas](docs/DIAGNOSTICO.md)
- [Proposta SQL e roteiro de saneamento do legado](docs/PREVENCAO_SQL.md)
- [Conferência da entrega e reprodução em clone limpo](docs/ENTREGA.md)
- [Roteiro para apresentação técnica](docs/APRESENTACAO.md)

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

Valores monetários são textos decimais no JSON. Cada registro mantém o original decodificado e sua localização; os bytes exatos permanecem nas entradas identificadas pelos hashes.

Código de saída `0`: execução sem pendências; `2`: execução concluída com pendências; `1`: falha operacional ou entrada estruturalmente inválida. Nos dados do case, o resultado esperado é **2**, com 13 ocorrências de eventos: seis aceitas, seis pendentes e uma cópia idêntica descartada. O descarte é lógico; conteúdo e origem são preservados.

Duplicatas idênticas são consolidadas; versões divergentes, estornos e dados inválidos ficam pendentes. Datas simples seguem a regra do case; horários exigem confirmação do fuso. Conflitos cadastrais preservam as alternativas e ficam nulos nos campos consolidados.

O subtotal de pagamentos aceitos é **parcial**, referente aos arquivos recebidos; não representa saldo histórico ou líquido. `saldo_definitivo` permanece nulo. O escopo real de unicidade dos eventos e a validação de dígitos verificadores CNJ continuam pendentes de confirmação.

Reexecutar com as mesmas entradas gera os mesmos bytes de saída. As limitações operacionais e a interpretação de saídas anteriores estão na [conferência da entrega](docs/ENTREGA.md).

## Integridade

Para conferir os arquivos contra o manifesto de integridade:

```powershell
python -c "import hashlib,json,pathlib; m=json.loads(pathlib.Path('docs/entradas.sha256.json').read_text(encoding='utf-8')); divergentes=[p for p,h in m.items() if hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()!=h]; print('Arquivos divergentes:', divergentes); raise SystemExit(bool(divergentes))"
```

Execute os comandos na raiz do repositório. A verificação deve informar `Arquivos divergentes: []`.

## Uso de IA e conferência

Codex auxiliou a análise, o código, o SQL e a revisão. A conferência utilizou leitura integral dos dados, expectativas independentes nos testes, cálculos com `Decimal`, hashes, reexecução determinística e um clone limpo. O SQL foi executado em PostgreSQL embarcado via PGlite. Hipóteses de negócio permanecem explícitas; não houve carga em servidor externo ou produção.

O PDF foi renderizado com ferramentas temporárias locais, excluídas pelo `.gitignore`; elas não são dependências do projeto. O diagnóstico usa o enunciado e os dados fornecidos, sem validação jurídica externa.
