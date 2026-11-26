# BZR Group — Case Python Júnior

Investigação e limpeza de dados de precatórios para o processo seletivo da BZR Group.
Requisitos: [ENUNCIADO.md](ENUNCIADO.md).

## Estado atual

Etapa de diagnóstico inicial concluída. O programa de limpeza, seus testes e as propostas SQL ainda serão implementados.

- [Inventário e integridade das entradas](docs/INVENTARIO.md)
- [Diagnóstico, regras propostas, prevenção e dúvidas](docs/DIAGNOSTICO.md)

Os arquivos em `dados/`, o esquema SQL e os enunciados são entradas originais e não devem ser editados. As futuras saídas serão gravadas em `saidas/`, fora do versionamento.

## Ambiente

Python 3.10 ou superior (inspeção realizada com Python 3.12.3). Ainda não há dependências de execução nem comando de limpeza. Para preparar um ambiente no PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe --version
```

Para conferir os arquivos contra o manifesto de integridade:

```powershell
python -c "import hashlib,json,pathlib; m=json.loads(pathlib.Path('docs/entradas.sha256.json').read_text(encoding='utf-8')); divergentes=[p for p,h in m.items() if hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()!=h]; print('Arquivos divergentes:', divergentes); raise SystemExit(bool(divergentes))"
```

Execute os comandos na raiz do repositório. A verificação deve informar `Arquivos divergentes: []`.

## Uso de IA e conferência

Foi utilizado Codex para ler o enunciado, inspecionar as entradas e elaborar o diagnóstico inicial. As afirmações foram conferidas com leitura integral dos arquivos, referências de linhas, contagens e cálculos com `Decimal` em Python. Hashes SHA-256 foram registrados para verificar a preservação dos originais. A duplicidade idêntica foi comparada campo a campo; as hipóteses de versão de evento, autoridade das fontes e fuso estão explicitamente pendentes. Esta etapa não executou limpeza nem validou comportamento em um banco real.

O PDF foi renderizado com ferramentas temporárias locais, excluídas pelo `.gitignore`; elas não são dependências do projeto. O diagnóstico usa o enunciado e os dados fornecidos, sem validação jurídica externa.
