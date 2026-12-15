# ISSUES — prof_iseduc

Registro de tarefas, melhorias e correções. Toda issue relevante deve conter
objetivo, implementação, critérios de aceite, bateria de testes, evidências e
status.

## Convenção de status

- `🔴` aberto
- `🟡` em andamento
- `🟢` concluído
- `⚪` backlog/ideia

## Índice

| ID | Título | Status | Data |
|---|---|---|---|
| IS-001 | Scaffold do projeto, configuração e documentação | 🟢 | 2026-12-15 |
| IS-002 | Banco SQLite, modelos SQLAlchemy e migrações Alembic | ⚪ | - |
| IS-003 | Job runner em subprocesso, logs estruturados e retomada | ⚪ | - |
| IS-004 | Playwright: sessão, login, perfil e iframes do iSeduc | ⚪ | - |
| IS-005 | Calendário letivo: feriados, sábados letivos e regra de não-futuro | ⚪ | - |
| IS-006 | Planejamento: carga 40, fila de planos e detecção de buracos/duplicidade | ⚪ | - |
| IS-007 | Portal: registro de aulas em lote com releitura pós-salvamento | ⚪ | - |
| IS-008 | Portal: raspagem do histórico de aulas e reconciliação | ⚪ | - |
| IS-009 | Notas: leitura, lançamento NM1/NM2/NM3, mensal × anual, 0→4 e piso | ⚪ | - |
| IS-010 | Recuperação: RM → RPT, replicação e detecção de bloqueios/divergências | ⚪ | - |
| IS-011 | Fichas de rendimento: download PDF, parser e consolidado JSON/HTML | ⚪ | - |
| IS-012 | Dashboards: rendimento, pendências, faltantes e registros | ⚪ | - |
| IS-013 | API FastAPI local | ⚪ | - |
| IS-014 | UI Streamlit do professor | ⚪ | - |
| IS-015 | CLI Typer para operações em lote | ⚪ | - |
| IS-016 | QA: fixtures do portal, testes unitários/integração/E2E | ⚪ | - |
| IS-017 | Bootloader inicial (Playwright/Streamlit) + workspaces por escola/ano/professor | 🟡 | 2026-12-15 |

---

## IS-001 — Scaffold do projeto, configuração e documentação 🟢

### Objetivo
Criar a estrutura de diretórios, pacotes Python, configurações iniciais e
documentação base do `prof_iseduc`.

### Implementação
- [x] Estrutura `app/`, `api/`, `core/`, `portal/`, `persistence/`, `jobs/`, `cli/`
- [x] Estrutura `artifacts/`, `data/`, `tests/{unit,integration,e2e,fixtures,screenshots,videos,reports}`
- [x] `README.md`, `AGENTS.md`, `ARCHITECTURE.md`, `ISSUES.md`
- [x] `TESTING.md`, `TEST_CASES.md`, `TEST_REPORT.md`
- [x] `requirements.txt`, `pyproject.toml`, `.env.example`, `.gitignore`

### Critérios de aceite
- Estrutura criada e documentada.
- Nenhum segredo/dado de aluno versionado.

### Status
Estrutura inicial criada. Sem código de produção ainda.

---

## IS-017 — Bootloader inicial (Playwright/Streamlit) + workspaces por escola/ano/professor 🟡

### Objetivo
Estação zerada: professor aperta um botão, abre a janela de login do portal,
digita a credencial, e o robô coleta nome do professor, nome da escola,
disciplinas e turmas com RA e nomes dos alunos, criando workspaces separados
(para duas escolas ou transferência no meio do ano).

### Implementação
- [x] `core/paths.py` (diretórios locais)
- [x] `persistence/workspaces.py` (id por ano+escola+professor, JSON atômico, listar/carregar/remover)
- [x] `portal/bootloader.py` (Playwright: espera login manual, seleciona perfil,
      coleta escolas, cards turma/disciplina, alunos via Notas)
- [x] `jobs/portal_bootstrap.py` (execução em subprocesso + status/log)
- [x] `app/bootloader.py` (Streamlit: estação zerada, botão, log/status e workspaces)
- [x] `run_bootloader.bat`, `workspaces/` e `.gitignore`
- [x] Teste real de coleta via Playwright (login automático de validação): 1 escola,
      2 turmas, 11 disciplinas, 18 alunos I-A e 20 alunos I-B; sem salvar workspace
- [ ] Teste real do botão/Streamlit com login manual + evidência de tela
- [ ] Teste automatizado com fixture/mock do portal

### Critérios de aceite
- Sem workspaces, a tela mostra estado zerado e o botão.
- Clicar abre a janela real do portal; após login manual, coleta professor,
  escola(s), disciplinas, turmas e alunos.
- Cada escola gera `workspaces/<id>/workspace.json` separado, sem misturar.
- Falha/login demorado gera status de erro e log, sem travar a UI.

### Bateria de testes
- [x] Unitário: geração de id, normalização de turmas/alunos e salvar/listar/remover workspace (`tests/unit/test_workspaces.py`).
- [x] Coleta real (script de validação Playwright): professor, escola, 2 turmas, disciplinas e alunos (18/20).
- [ ] Integração/E2E real via botão do Streamlit: login manual + coleta completa.
- [ ] Exceção: janela fechada antes do login / timeout de login.
- [ ] Regressão: dois workspaces de escolas diferentes coexistindo.
