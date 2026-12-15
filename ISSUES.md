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
| IS-018 | Pacote de Cadastros: exportação no prof_iseduc + importação/exportação no SysAva (admin + CLI) | 🟢 | 2026-12-15 |
| IS-019 | Launcher Windows automatizado: detecta/instala Python 3.11 (winget ou instalador oficial), cria .venv e instala dependências | 🟢 | 2026-12-15 |
| IS-020 | Estação: telas de Aulas e Notas (coleta Playwright + visualização) e backup de final de ano (.zip com manifesto) | 🟢 | 2026-12-15 |
| IS-021 | Notas: coleta em lote de todas as turmas/disciplinas e todos os trimestres numa única sessão (backup completo) | 🟢 | 2026-12-15 |
| IS-022 | Login local multi-professor (credenciais individuais), vínculo workspace↔professor, troca de professor/workspace e bloqueio de login do portal de outro professor | 🟢 | 2026-12-15 |
| IS-023 | Credenciais do portal no Windows: keyring (Credential Manager) + fallback DPAPI + sessão persistente Playwright (storage_state) | 🟢 | 2026-12-15 |
| IS-024 | Dashboard com abas Aulas, Notas, Planejamento de aulas para registro, Consolidação de aulas e Backup | 🟢 | 2026-12-15 |
| IS-025 | Menu principal `prof_iseduc.bat`/`prof_seduc.bat` com apresentação, passo a passo e links dos serviços | 🟢 | 2026-12-15 |
| IS-026 | Horário semanal derivado das aulas coletadas + sugestão automática de horário no planejamento | 🟢 | 2026-12-15 |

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

---

## IS-018 — Pacote de Cadastros prof_iseduc ↔ SysAva 🟢

### Objetivo
Permitir que o SysAva comece zerado e receba do prof_iseduc os cadastros extraídos do iSeduc (escola, turmas, disciplinas e alunos), com exportação/importação idempotente e dry-run.

### Implementação
- [x] `prof_iseduc/core/cadastros.py`: schema, validação, `.zip` com JSON+CSV, leitura e fusão em workspace
- [x] `prof_iseduc/persistence/workspaces.py`: `aplicar_pacote_cadastros`
- [x] `prof_iseduc/app/cadastros.py` + `run_cadastros.bat`: sessão Streamlit de importar/exportar
- [x] ``SysAva/services/cadastros_prof_iseduc.py``: validar/ler, `planejar_importacao` (dry-run/diff) e `importar_pacote` (apply idempotente)
- [x] `SysAva/views/admin.py`: bloco **5️⃣ Importar / Exportar Cadastros (prof_iseduc)**
- [x] `SysAva/scripts/importar_cadastros_prof_iseduc.py`: CLI dry-run/apply
- [x] Testes unitários nos dois projetos (`tests/unit/test_cadastros.py`, `SysAva/tests/test_cadastros_prof_iseduc.py`)

### Critérios de aceite
- Exportar `.zip` de um workspace e importar no SysAva sem duplicar registros.
- Reimportar o mesmo pacote é idempotente (tudo existente, 0 novos).
- Admin mostra prévia/dry-run antes de aplicar e permite exportar o cadastro atual.
- Funciona com banco SysAva zerado (cria escola, turmas, disciplinas, alunos e professor opcional).

### Status
Implementado e testado: unitários (7 prof_iseduc / 3 SysAva), CLI dry-run real e roundtrip exportação SysAva → pacote → dry-run (3 turmas, 23 disciplinas, 67 alunos existentes). Falta validação visual final na UI do admin em produção.

---

## IS-019 — Launcher Windows automatizado (Python 3.11) 🟢

### Objetivo
Permitir que outro professor rode `run_bootloader.bat`/`run_cadastros.bat` numa
máquina sem Python 3.11, com detecção e instalação automática do Python 3.11.

### Implementação
- [x] `scripts/setup_windows.ps1` com 5 passos (detectar Python 3.11, instalar
      via winget ou instalador oficial 3.11.9 silencioso, criar/validar .venv,
      instalar dependências por hash do requirements, checar Chrome/Chromium e iniciar Streamlit)
- [x] `run_bootloader.bat` e `run_cadastros.bat` chamam o script PowerShell
- [x] Mensagens passo a passo e opção `-NoRun` para diagnóstico
- [x] Testado neste PC com `-NoRun`: Python 3.11 encontrado, `.venv` mantido,
      dependências instaladas e Chrome detectado.

### Pendência
- [ ] Testar em máquina limpa sem Python 3.11 (instalação via winget/instalador).

---

## IS-020 — Telas de Aulas/Notas e Backup de final de ano 🟢

### Implementação
- [x] `app/estacao.py` (porta 8522): navegação Aulas / Notas / Backup + `run_estacao.bat`
- [x] `portal/coleta.py` + `jobs/portal_coleta.py`: coleta Playwright de registros de aulas e notas do portal (login manual, subprocesso, status/log)
- [x] `persistence/workspace_data.py`: snapshots por workspace (`dados/aulas_registradas.json`, `dados/notas_portal.json`)
- [x] `core/backup.py`: backup `.zip` de final de ano por workspace ou todos, com `manifest.json`, excluindo segredos
- [x] Testes unitários de armazenamento e backup (`tests/unit/test_estacao_backup.py`)

### Validação
- `pytest tests/unit -q` → 9 passed (unitários).
- Falta validar visualmente no Streamlit e a coleta real de notas/aulas (portal estava indisponível no teste).

---

## IS-021 — Coleta de notas em lote (todas as disciplinas/trimestres) 🟢

### Implementação
- [x] `portal/coleta.py`: `executar_coleta_notas_lote(workspace, turma="", disciplina="", trimestres=[1,2,3])` — uma sessão de login, percorre turmas/disciplinas/trimestres e salva cada snapshot; falhas por item não interrompem o lote.
- [x] `jobs/portal_coleta.py`: `--trimestres 1,2,3`, turma/disciplina vazias = todas.
- [x] `app/estacao.py` → Notas: opções **Todas as turmas**, **Todas as disciplinas**, **Todos os trimestres (1, 2, 3)** + resumo das coletas salvas e seleção para visualizar.
- [x] Backup anual já inclui `dados/notas_portal.json` automaticamente.

### Validação
- `py_compile` OK; `pytest tests/unit -q` → 9 passed. Coleta real no portal pendente de validação visual/execução quando o portal estiver acessível.

---

## IS-022 — Login local multi-professor e trânsito entre workspaces 🟢

### Implementação
- [x] `persistence/usuarios.py`: contas locais individuais (PBKDF2-HMAC-SHA256 + salt), criar/autenticar/alterar senha/listar; `data/usuarios.json` fora do Git.
- [x] `app/auth_ui.py`: tela de primeiro acesso/login, logout, cadastro de outro professor (admin), filtro de workspaces por RA/nome e seletor de workspace ativo.
- [x] `app/estacao.py`: exige login; workspace ativo na barra lateral; Aulas/Notas/Backup usam o workspace logado; backup restrito aos workspaces do professor.
- [x] `app/cadastros.py`: exige login e lista apenas workspaces do professor.
- [x] `app/bootloader.py`: após coletar, oferece criar a conta local individual do professor (primeiro usuário = admin).
- [x] `portal/coleta.py`: bloqueia coleta se o RA logado no portal não for o professor do workspace.
- [x] Testes `tests/unit/test_usuarios.py` (múltiplos professores, senha errada, duplicado, troca/remoção).

### Validação
- `py_compile` OK; `pytest tests/unit -q` → 10 passed. Falta validação visual no Streamlit com troca de professor/workspace.

---

## IS-023 — Credenciais no Windows + sessão persistente do portal 🟢

### Implementação
- [x] `persistence/cofre.py`: salva usuário/senha do portal no Windows Credential Manager via `keyring` (serviço `prof_iseduc`, chave `portal:<RA>`); fallback DPAPI (`ConvertFrom-SecureString`) em `data/cofre_dpapi/`; resumo/remoção.
- [x] `persistence/sessoes.py`: salva/valida/remove `storage_state` do Playwright por professor em `data/sessoes_portal/` (fora do Git).
- [x] `portal/bootloader.py`: `_abrir_browser` aceita `storage_state`; `_aguardar_login_manual` auto-preenche credenciais salvas e mantém fallback manual; bootloader salva a sessão após login/coleta.
- [x] `portal/coleta.py`: coletas de aulas/notas usam sessão salva + credenciais do Windows automaticamente; continuam validando RA do workspace.
- [x] `app/estacao.py`: barra lateral “Credenciais / sessão do portal” para salvar no Windows, esquecer credenciais ou limpar sessão.
- [x] `keyring` adicionado ao requirements/pyproject; `.gitignore` ignora `data/*.json`, `data/sessoes_portal/`, `data/cofre_dpapi/` e `backups/`.
- [x] Testes `tests/unit/test_cofre_sessoes.py`; teste real de salvar/ler/remover no Windows Credential Manager (`keyring` WinVault).

### Validação
- `pytest tests/unit -q` → 12 passed; `keyring` WinVault gravou/leu/removeu credencial de teste. Falta validar visualmente no Streamlit e a coleta real com sessão/credenciais salvas.

---

## IS-024 — Dashboard: Aulas, Notas, Planejamento, Consolidação e Backup 🟢

### Implementação
- [x] `app/dashboard.py` + `run_dashboard.bat` (porta 8523; `setup_windows.ps1 -App dashboard`)
- [x] `persistence/planejamento.py`: CRUD de planos por workspace (`pendente`, `pronto`, `registrado`), unicidade turma/disciplina/número da aula
- [x] `core/consolidacao.py`: consolidação carga × registradas/aguardando/excluídas × prontas/pendentes × faltantes e percentual
- [x] Aba **Aulas** (métricas, situação, filtros e tabela), **Notas** (resumo e tabela por snapshot), **Planejamento** (formulário, filtros, alterar status/remover), **Consolidação** (métricas, tabela e gráfico), **Backup**
- [x] Reaproveita login local, workspace ativo e credenciais/sessão do portal
- [x] Testes `tests/unit/test_dashboard_planejamento.py`

### Validação
- `py_compile` OK; `pytest tests/unit -q` → 14 passed; `setup_windows.ps1 -App dashboard -NoRun` OK. Falta validação visual no Streamlit.

---

## IS-025 — Menu principal passo a passo 🟢

### Implementação
- [x] `scripts/menu_principal.ps1`: apresentação, resumo de workspaces/professores, status ONLINE/parado por porta e opções 1–7/0
- [x] `prof_iseduc.bat` e alias `prof_seduc.bat` chamando o menu
- [x] Passos na ordem: Bootloader → Estação → Dashboard → Cadastros; extras: preparar ambiente, abrir links e ver cadastros
- [x] Inicia cada serviço em nova janela reutilizando `scripts/setup_windows.ps1`

### Validação
- Parser PowerShell OK; menu renderizado e opções 0/7 testadas; serviços verificados por porta.

---

## IS-026 — Horário semanal derivado das aulas coletadas 🟢

### Implementação
- [x] `core/horario.py`: deriva dia da semana × horário × disciplina por turma a partir dos registros confirmados; `sugerir_horarios()` filtra por turma/disciplina/dia.
- [x] `persistence/workspace_data.py`: salva/carrega `dados/horario_semanal.json`.
- [x] `portal/coleta.py`: ao final da coleta de aulas, monta e salva o horário semanal automaticamente.
- [x] `app/dashboard.py` → Planejamento: expander com o horário semanal e selectbox de horário sugerido conforme turma/disciplina/data (com fallback para digitar manualmente).
- [x] Testes `tests/unit/test_horario.py`.

### Validação
- `py_compile` OK; `pytest tests/unit -q` → 16 passed.
- Próxima evolução (quando existir a tela de registro de aula): na primeira abertura de “Adicionar aula”, ler as opções do campo **Horário Planejado** do portal para montar o horário mesmo sem registros históricos.
