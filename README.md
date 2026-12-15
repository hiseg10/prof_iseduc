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

## Estação de trabalho (Aulas, Notas e Backup)

Execute `run_estacao.bat` (porta 8522; usa o mesmo `.venv`/setup automático):

- **Aulas:** botão para coletar os registros de aulas no portal iSeduc (janela de login manual), filtros por turma/disciplina/status e visualização dos registros salvos em `workspaces/<id>/dados/aulas_registradas.json`.
- **Notas:** seleção de turma/disciplina/trimestre, botão para coletar as notas no portal e visualização da tabela coletada (`workspaces/<id>/dados/notas_portal.json`).
- **Backup:** gera `.zip` de final de ano em `backups/` com todos os workspaces (ou um selecionado), manifesto e dados coletados, sem segredos; também permite baixar o arquivo.

## Configuração local (Windows)

O jeito recomendado em qualquer máquina Windows é usar os atalhos `.bat`, que
executam `scripts\setup_windows.ps1` passo a passo:

1. **Verifica Python 3.11** (`py -3.11`, PATH e caminhos comuns).
2. Se não existir, mostra as versões encontradas e pergunta se pode instalar o
   **Python 3.11 automaticamente**:
   - tenta `winget install --id Python.Python.3.11`;
   - se falhar, baixa o instalador oficial `python-3.11.9-amd64.exe` e instala
     em modo silencioso para o usuário atual, com `pip` e `py` launcher.
3. Cria/valida o `.venv` com Python 3.11 (recria se estiver em outra versão).
4. Instala as dependências do `requirements.txt` (controle por hash; só reinstala
   quando o arquivo muda).
5. Verifica o Chrome; se não houver, baixa o Chromium do Playwright.
6. Inicia o app Streamlit escolhido.

Manual (equivalente):
```powershell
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
