# Inventário inicial das entradas

Inspeção em 26/11/2026. Caminhos relativos à raiz do repositório. Linhas citadas no diagnóstico são físicas, contadas a partir de 1. Índices de objetos JSON também começam em 1.

## Arquivos

| Arquivo | Registros | Formato observado | Papel |
|---|---:|---|---|
| `dados/tribunal.csv` | 5 | Separador `;`, valores brasileiros; bytes incompatíveis com UTF-8 | Cadastro recebido do tribunal |
| `dados/hub.csv` | 5 | UTF-8, separador `,`, decimais com ponto | Exportação do sistema |
| `dados/pagamentos.json` | 13 | JSON UTF-8, lista de objetos | Eventos recebidos; 11 IDs distintos |
| `dados/apresentacoes.json` | 6 | JSON UTF-8, lista de objetos | Apresentações; origem não documentada |
| `DOCUMENTACAO_TRIBUNAL.md` | — | Markdown UTF-8, versão declarada 2.1 | Contrato de integração |
| `schema.sql` | 2 tabelas | DDL com construções de PostgreSQL | Modelo atual, sem dados do banco |
| `ENUNCIADO.md` | — | Markdown UTF-8 | Regras e entregas do exercício |
| `case.pdf` | 2 páginas | Texto em contornos gráficos, sem texto extraível pelos leitores utilizados | Enunciado em PDF |

Cabeçalhos têm 3 colunas no tribunal e 5 no Hub; todas as linhas de dados têm a quantidade esperada de colunas quando lidas com o separador observado. Os JSONs são sintaticamente válidos e contêm objetos. A validade sintática não garante validade de negócio.

O tribunal pode ser decodificado sem perda com CP1252 ou ISO-8859-1 para os bytes presentes: `0xED` e `0xE3` aparecem nos nomes. Esses bytes não permitem distinguir as duas codificações. CP1252 é uma hipótese operacional de leitura, não uma identificação definitiva. Não usar substituição silenciosa de caracteres.

## Cobertura e totais

Chave de comparação exploratória: os 20 dígitos do processo, removendo apenas a pontuação conhecida. Isso não valida os dígitos verificadores CNJ.

| Situação | Quantidade / valor |
|---|---:|
| Processos distintos no conjunto dos dois CSVs | 6 |
| Processos comuns aos dois CSVs | 4 |
| Exclusivo do tribunal: `0067890-65.2016.8.26.0053` | 1 |
| Exclusivo do Hub: `0056789-54.2017.4.03.6100` | 1 |
| Soma do valor de face do tribunal | R$ 104.300,00 |
| Soma do valor de face do Hub | R$ 120.300,00 |
| Hub menos tribunal | R$ 16.000,00 |

A diferença se decompõe em R$ 22.000,00 exclusivos do Hub, menos R$ 7.000,00 exclusivos do tribunal, mais R$ 1.000,00 de divergência no processo `0023456-21.2020.8.26.0053`. Não é prova de erro no saldo de pagamentos nem de exclusão indevida: não foram fornecidos datas de extração, escopo das carteiras ou totais pagos do banco.

As seis apresentações correspondem ao conjunto dos seis processos dos CSVs. As cinco apresentações existentes no Hub coincidem textualmente com as do JSON. Dos 13 eventos, um tem processo vazio; os outros referenciam processos presentes no conjunto dos CSVs após normalização de formato.

## Integridade

O manifesto `docs/entradas.sha256.json` registra os hashes dos oito arquivos de entrada. O primeiro commit preserva suas versões originais. Para comparar, usar o comando do README. Ler CSVs explicitamente como texto preserva zeros à esquerda; abrir e salvar no Excel não faz parte da investigação.

As pastas `.tmp-pdf-tools/`, `.venv/` e `saidas/` ficam fora do Git. Este inventário registra as entradas originais; a primeira implementação já permite gerar resultados auditáveis em `saidas/`, sem editar essas entradas.
