# prof_iseduc

Aplicação local para o professor automatizar e auditar as operações feitas no portal **iSeduc**, com foco em:

- registro de aulas (planos, conteúdo, frequência e recursos);
- lançamento de notas (NM1/NM2/NM3) e recuperações (RPT/RM);
- raspagem e reconciliação do histórico de aulas;
- download e consolidação das fichas de rendimento;
- dashboards de acompanhamento (rendimento, pendências, faltantes e buracos).

## Status

Projeto em fase de **estruturação inicial**. Já existe o bootloader inicial
(Playwright + Streamlit) que coleta professor, escola(s), disciplinas, turmas e
alunos do portal e cria um **workspace** separado por escola/ano/professor em
`workspaces/`.

## Stack

- Python 3.11
- FastAPI + Uvicorn (API local)
- Streamlit (UI do professor)
- Playwright (automação do portal)
- SQLite + SQLAlchemy 2 + Alembic
- Pydantic v2
- Typer (CLI)
- pytest + Playwright (testes)

Visão completa em [ARCHITECTURE.md](ARCHITECTURE.md).

## Estrutura

```
app/            UI Streamlit (bootloader em app/bootloader.py)
api/            API local FastAPI
core/           Regras puras (calendário, planejamento, notas, recuperação, fichas)
portal/         Automação do iSeduc (Playwright; bootloader.py)
persistence/    Modelos SQLAlchemy, repositórios e workspaces (JSON inicial)
jobs/           Executor de tarefas em subprocesso, logs e retomada
cli/            Comandos de linha de comando
artifacts/      Planos de aula, logs, fichas, payloads (conteúdo ignorado no Git)
data/           Banco SQLite local / status local (ignorado no Git)
workspaces/     Um diretório/json por escola-ano-professor (ignorado no Git)
tests/          Unitários, integração, E2E, fixtures, screenshots e relatórios
```

## Bootloader inicial (estação zerada)

1. Execute `run_bootloader.bat` (cria `.venv`/instala dependências na primeira vez) ou:
   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run app\bootloader.py --server.port 8520
   ```
2. Clique em **Conectar ao portal iSeduc**.
3. Na janela do navegador aberta, digite usuário e senha do iSeduc.
4. O robô detecta o login, seleciona o perfil, percorre as escolas e coleta
   professor, escola(s), disciplinas, turmas e alunos (RA + nome), salvando um
   workspace por escola em `workspaces/<id>/workspace.json`.

> Se o professor trabalhar em duas escolas ou for transferido no meio do ano,
> cada escola/ano gera um workspace próprio (não mistura dados).

## Cadastros (importar / exportar com o SysAva)

- **prof_iseduc:** execute `run_cadastros.bat` (ou `streamlit run app\cadastros.py --server.port 8521`) para baixar o pacote `.zip` de cadastros do workspace ou importar um pacote para um workspace.
- **SysAva:** em **Admin → Configuração → Importar / Exportar Cadastros (prof_iseduc)** faça upload do `.zip`, veja a prévia/dry-run e aplique; também é possível exportar os cadastros atuais do SysAva no mesmo formato.
- **CLI SysAva:** `python scripts/importar_cadastros_prof_iseduc.py --file cadastros.zip` (dry-run) e `--apply` para gravar.
- O pacote contém `cadastros.json`, `manifest.json` e CSVs (escola, professor, turmas, disciplinas, alunos, matrículas), sem notas nem credenciais.

## Configuração local

```powershell
cd E:\dev\prof_iseduc
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

Copie `.env.example` para `.env` e preencha as credenciais do portal. **Nunca** versione `.env`, banco local, logs com dados de alunos ou fichas.

## Documentação

- [AGENTS.md](AGENTS.md) — regras e limites para agentes
- [ARCHITECTURE.md](ARCHITECTURE.md) — arquitetura, camadas, fluxos e modelo de dados
- [ISSUES.md](ISSUES.md) — backlog e registro de entregas
- [TESTING.md](TESTING.md) — protocolo obrigatório de testes e evidências
- [TEST_CASES.md](TEST_CASES.md) — cenários e casos de teste
- [TEST_REPORT.md](TEST_REPORT.md) — modelo e histórico de execuções
- [Ideias_Agents_Issues_Testings.md](Ideias_Agents_Issues_Testings.md) — referência original de QA

## Privacidade e segurança

O repositório é local, mas credenciais, RA, nomes, notas e frequência de alunos não podem ser versionados. Dados de execução ficam em `data/` e `artifacts/`, fora do Git.
