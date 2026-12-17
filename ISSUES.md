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
| IS-027 | App unificado (st.navigation), shell desktop pywebview, build PyInstaller/Inno + GitHub Actions e modo cloud | 🟢 | 2026-12-15 |
| IS-028 | Configurações: tipo de carga (anual/mensal), rótulos, grade semanal por disciplina e geração de planos da semana | 🟢 | 2026-12-15 |
| IS-029 | Configurações anuais: calendário letivo, horários/intervalos da escola, ementas por PDF SEDUC (extrator CLI + UI) e exibição no planejamento | 🟢 | 2026-12-15 |
| IS-030 | Calendário oficial SEDUC/PI 2026 pré-configurado + ementa de curso técnico integrado (componentes, séries, competências/habilidades/referências) | 🟢 | 2026-12-15 |
| IS-031 | Planejamento: frequência/lista de faltas na aula individual (configurável em Configurações) + aba de planejamento trimestral imprimível com dados dos PDFs | 🟢 | 2026-12-15 |
| IS-032 | Assistente virtual não invasivo (navegação, geração de planos, agenda) + Agenda de compromissos + tokens OpenAI/DeepSeek/Gemini em Configurações | 🟢 | 2026-12-15 |
| IS-033 | Instalador Windows (Inno Setup) com escolha de pasta, atalhos Iniciar/Desktop e dados do professor em Documentos\prof_iseduc incl. troca SysAva | 🟢 | 2026-12-15 |
| IS-034 | Ícone próprio inspirado no iSEDUC Escola (executável, setup, atalhos e favicon da página) | 🟢 | 2026-12-15 |
| IS-035 | Registro de planos de aula no portal (com faltas) + lançamento/atualização de notas (NM1–NM3, recalcular e conferir) | 🟡 | 2026-12-15 |
| IS-036 | Assistente baixa Fichas de Rendimento, gera página rendimento_situacao (estilo SysAva) e aciona bot de notas + recuperações RPT | 🟡 | 2026-12-15 |
| IS-037 | `build.bat` na raiz para gerar o build Windows com duplo clique | 🟢 | 2026-12-15 |
| IS-038 | Importar do SysAva: notas, frequência, aulas e grade horária (pasta ou zip de backup) | 🟢 | 2026-12-15 |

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

---

## IS-027 — App unificado + shell desktop + build + modo cloud 🟢

### Implementação
- [x] `app/main.py`: app único com `st.navigation` (Início, Bootloader, Aulas, Notas, Planejamento, Consolidação, Cadastros, Backup), login local/workspace/credenciais únicos.
- [x] `app/cadastros.py` convertido em `render(user, ws)`; bootloader/estacao/dashboard sem `set_page_config` no topo.
- [x] `desktop_shell.py`: sobe Streamlit oculto em porta livre, aguarda `/_stcore/health` e abre janela única via `pywebview` (fallback navegador); encerra servidor ao fechar.
- [x] `run_desktop.bat`, `setup_windows.ps1 -App desktop`, menu principal opção `[9]`.
- [x] Build: `prof_iseduc.spec`, `scripts/build_windows.ps1`, `installer/prof_iseduc.iss`, `.github/workflows/windows-build.yml`.
- [x] `PROF_ISEDUC_MODE=cloud`: banner e bloqueio das ações de automação do portal (Bootloader/coletas) mantendo consulta/planejamento/cadastros.
- [x] `pywebview` e `pyinstaller` adicionados às dependências; `build/` e `dist/` no `.gitignore`.

### Validação
- `py_compile` OK; `pytest tests/unit -q` → 16 passed; `desktop_shell.py --check` subiu o servidor unificado e respondeu health; UI unificada carregou a tela de login no Playwright sem erros de console.
- Falta gerar o build real no Windows/CI e testar `prof_iseduc.exe` em máquina limpa.

---

## IS-028 — Configurações de carga horária/rótulos/grade semanal 🟢

### Implementação
- [x] `persistence/grade_horaria.py`: config por workspace (`dados/grade_horaria.json`) com tipos de carga por disciplina, rótulos, grade horários × dias por turma, preenchimento/limpeza de rótulos com disciplina e exportação para `horario_semanal.json` (`fonte=settings`, `manual=True`, com `tipo_carga`).
- [x] `app/configuracoes.py`: página **Configurações** no app unificado com abas Tipos de carga, Rótulos e Grade semanal; data_editor para tipos e grade; preencher/limpar rótulos selecionados com disciplina; tabela do horário efetivo; botão “Gerar planos da semana” (cria planos pendentes no Planejamento, sem duplicar).
- [x] `portal/coleta.py`: coleta de aulas não sobrescreve o horário manual salvo em Configurações.
- [x] Navegação `app/main.py`: nova página Configurações (⚙️).
- [x] Testes `tests/unit/test_grade_horaria.py`.

### Validação
- `py_compile` OK; `pytest tests/unit -q` → 17 passed. Falta validação visual da página no Streamlit.

---

## IS-029 — Calendário anual, horários da escola e ementas dos PDFs SEDUC 🟢

### Implementação
- [x] `core/pdf_planejamento.py`: extrai texto de PDFs (pdfplumber), calendário anual por heurística (início/fim, trimestres, feriados, sábados letivos) e ementas por disciplina (EMENTA/OBJETIVOS/CONTEÚDOS/UNIDADES/AVALIAÇÃO/CRONOGRAMA e blocos por trimestre).
- [x] `persistence/config_anual.py`: `calendario_anual.json`, `horarios_aula.json` e `ementas.json` por workspace; horários sincronizam a grade semanal (intervalos de aula e mapa de intervalos).
- [x] `app/configuracoes.py`: abas **Calendário anual**, **Horários das aulas** e **Ementas** + upload múltiplo de PDFs SEDUC que importa calendário/ementas e permite revisar/editar cada ementa.
- [x] `app/dashboard.py` → Planejamento: mostra a ementa da disciplina selecionada (resumo, objetivos, conteúdos e trimestres).
- [x] `scripts/extrair_pdfs_planejamento.py`: CLI com `--pasta`/`--arquivo`, dry-run para JSON e `--workspace-id ... --apply` para salvar no workspace.
- [x] Testes `tests/unit/test_pdf_planejamento.py`.

### Validação
- `py_compile` OK; `pytest tests/unit -q` → 21 passed; `AppTest` da página Configurações renderizou as 6 abas sem exceções. Falta testar com PDFs reais da SEDUC e validação visual no navegador.

---

## IS-030 — Calendário SEDUC/PI 2026 padrão + ementas de curso técnico integrado 🟢

### Implementação
- [x] Calendário 2026 extraído do PDF oficial e empacotado em `config/calendarios/seduc_piaui_2026.json`; `config_anual.calendario_padrao()` carrega esse calendário automaticamente quando o ano letivo coincide e o workspace ainda não salvou calendário próprio (19/02–17/12/2026; 3 trimestres com dias/limites; 17 feriados e 10 sábados letivos).
- [x] Parser ajustado ao layout real do PDF SEDUC: trimestres com `dias_letivos`/`limite_iseduc`, datas de feriados/sábados letivos em tabelas mensais (inclusive listas/ranges na mesma linha da grade), e sem confundir PDF de calendário com ementa.
- [x] Ementas de curso técnico: segmentação por `Componente curricular:` (com continuação de título), preservando todos os componentes; extração de `série`, `carga_horária`, `resumo` (EMENTA), `objetivos` (competências + habilidades), `competencias`, `habilidades`, `referencias`; PDFs de ementa não geram calendário.
- [x] UI de Ementas exibe série/carga horária e permite revisar referências bibliográficas.
- [x] Testes novos para layout SEDUC 2026 e ementa multi-componente.

### Validação
- PDF calendário 2026: 3 trimestres, 17 feriados, 10 sábados letivos, sem ementa falsa.
- PDF ementa 2024 (Desenvolvimento de Sistemas): **23 componentes** extraídos com série/CH/resumo/competências/habilidades/referências; `pytest tests/unit -q` → 23 passed.

---

## IS-031 — Frequência na aula individual + planejamento trimestral imprimível 🟢

### Implementação
- [x] `persistence/planejamento.py`: plano de aula ganha `frequencia` (`faltas` com RA/nome, `total_alunos`, `presentes`); `adicionar_plano` e `atualizar_frequencia`.
- [x] `persistence/config_anual.py`: `config_pedagogica.json` (habilita/desabilita frequência e `alunos_ignorados` por turma), `carregar/salvar_config_pedagogica`, `alunos_para_frequencia`; ementas padrão do curso técnico (23 componentes) carregadas como fallback e busca por nome aproximado (`obter_ementa`).
- [x] `app/dashboard.py`: página Planejamento dividida em abas **Aula individual** (multiselect de faltas ao criar/editar plano, contagem de presentes/faltas) e **Planejamento trimestral** (turma/disciplina/trimestre; período/dias/limite do calendário SEDUC; feriados e sábados letivos; ementa/objetivos/referências; campos editáveis de metodologia/recursos/avaliação/observações; tabela de planos do trimestre; download HTML A4 com `window.print()`).
- [x] `persistence/planejamento_trimestral.py` + `core/planejamento_trimestral.py`: persistência dos textos por turma/disciplina/trimestre e geração do HTML imprimível com assinaturas professor/coordenação.
- [x] `app/configuracoes.py`: nova aba **📋 Frequência** (toggle + lista de alunos por turma com coluna "Incluir na frequência"); Ementas exibem por disciplina do workspace usando busca aproximada.
- [x] Ementas padrão empacotadas em `config/ementas/desenvolvimento_sistemas_2024.json`.
- [x] Testes `tests/unit/test_planejamento_trimestral.py`.

### Validação
- `py_compile` OK; `pytest tests/unit -q` → 25 passed; smoke `AppTest` da página Planejamento renderizou abas, multiselect de faltas e botão de download sem exceções.

---

## IS-032 — Assistente virtual, Agenda e tokens de IA 🟢

### Implementação
- [x] `core/assistente.py`: guia de navegação do app (respostas locais por palavras-chave), detecção de consulta/agendamento de compromissos em linguagem natural, system prompt, prompt de plano de aula e modelo básico offline.
- [x] `persistence/agenda.py`: agenda local por professor (`data/agenda/<user>.json`) com adicionar/listar/próximos/atualizar status/remover/texto.
- [x] `persistence/assistente.py`: provedores OpenAI, DeepSeek (OpenAI-compatível) e Gemini; preferências de provedor/modelo em `data/ia_config.json`; tokens no cofre do Windows (`cofre.salvar_segredo/obter_segredo/resumo_segredo/remover_segredo`, keyring/DPAPI); cliente HTTP com mensagens de erro sem expor token; teste de conexão.
- [x] `app/configuracoes.py`: aba **🤖 IA / Assistente** com provedor/modelo padrão, salvar/testar/remover token de cada provedor.
- [x] `app/assistente.py`: página **Assistente** (não invasiva) com abas **Conversar** (chat, navegação, agenda por comando, IA quando há token), **Gerar plano de aula** (usa ementa/calendário, gera/edita/baixa .md/salva na fila com detalhes) e **Agenda** (próximos + agendamento rápido).
- [x] `app/agenda.py`: página **Agenda** com CRUD de compromissos (adicionar, concluir/reabrir, remover, filtros).
- [x] `app/main.py`: novas páginas **Assistente** e **Agenda** na navegação lateral; `persistence/planejamento.py` aceita `detalhes` do plano gerado e o Dashboard exibe o plano detalhado.
- [x] Testes `tests/unit/test_assistente.py`.

### Validação
- `py_compile` OK; `pytest tests/unit -q` → 30 passed; smoke `AppTest` de Assistente, Agenda e Configurações sem exceções. Chamadas HTTP OpenAI/Gemini testadas com mocks; falta testar com tokens reais e validar visualmente o chat/gerador.

---

## IS-033 — Instalador Windows com pasta escolhida, atalhos e dados em Documentos 🟢

### Implementação
- [x] `installer/prof_iseduc.iss`: wizard com página de escolha da pasta (`DisableDirPage=no`), tarefas de atalho no Menu Iniciar e Área de Trabalho, diretórios de dados em `{userdocs}\prof_iseduc` (`data`, `workspaces`, `backups`, `troca_sysava`, `artifacts`, `uninsneveruninstall`), versão 1.1.0.
- [x] `core/paths.py`: no executável congelado, dados graváveis em `Documentos\prof_iseduc` (detecta Documentos redirecionado do Windows; `PROF_ISEDUC_HOME` sobrescreve para testes/portátil).
- [x] `app/cadastros.py`: exportação salva pacote .zip em `Documentos\prof_iseduc\troca_sysava`; importação aceita arquivo da pasta de troca além do upload.
- [x] `scripts/build_windows.ps1`: localiza `ISCC.exe` (PATH, `%LOCALAPPDATA%\Programs\Inno Setup 6`, Program Files), gera `dist\prof_iseduc_setup.exe`; encerra instâncias `prof_iseduc` antes do PyInstaller limpar `dist`.
- [x] `core/backup.py` usa `paths.BACKUPS_DIR` (mesma pasta de dados em Documentos).

### Validação
- Build completo OK (PyInstaller + zip + Inno Setup); instalação silenciosa de teste criou `prof_iseduc.exe`, atalhos no Iniciar/Desktop e pastas em `Documentos\prof_iseduc`; executável instalado respondeu `--check` exit 0; desinstalação removeu programa e atalhos mantendo dados.

---

## IS-034 — Ícone próprio (iSEDUC Escola) 🟢

### Implementação
- [x] `scripts/gerar_icone.py`: gera `assets/prof_iseduc.png` (1024/512) e `assets/prof_iseduc.ico` multi-resolução (16–256 px) com fundo verde, livro azul/amarelo com estrela branca e textos “Prof. iSEDUC”.
- [x] `prof_iseduc.spec`: `icon=assets/prof_iseduc.ico` no executável e `assets/` empacotado como data.
- [x] `installer/prof_iseduc.iss`: `SetupIconFile` e `UninstallDisplayIcon` usando o ícone; atalhos herdam o ícone do executável.
- [x] `app/main.py`: favicon da página Streamlit com `assets/prof_iseduc.png` (fallback emoji).

### Validação
- Ícone gerado e conferido visualmente; assets presentes; falta rebuild `prof_iseduc_setup.exe`/zip e conferir ícone nos atalhos.

---

## IS-035 — Registro de aulas e notas no portal 🟡

### Implementação
- [x] `core/registro.py`: seleção/validação de planos para registro, matching de horário do portal, faltas do plano, normalização de notas (0–10), payload de notas e comparação esperado × relido.
- [x] `portal/registro.py`: fluxo Playwright de registro de aula (card → Registro de aulas → duplicidade → Adicionar aula → Tipo/Data/Horário/Conteúdo/Estratégia → abas Plano/Frequência/Recursos → finalizar/confirmar) com marcação de faltas; fluxo de notas (card Notas → trimestre → editar NM1/NM2/NM3 com blur → Recalcular Média → reload/relê/conferir).
- [x] `jobs/portal_registro.py`: job em subprocesso para aulas (`--plano-ids`, `--dry-run`) e notas (`--turma-codigo`, `--disciplina`, `--trimestre`, `--alvos`, `--dry-run`), status/log em `registro_status.json`.
- [x] `persistence/notas_locais.py`: caderno local editável por workspace (`notas_locais.json`); `persistence/planejamento.py`: `marcar_registrado`.
- [x] `app/estacao.py`: Aulas → seleção de planos e botão **Registrar planos selecionados no portal** (com simulação e andamento/log); Notas → tabela editável NM1/NM2/NM3, salvar localmente e **Registrar/atualizar notas no portal**.
- [x] Testes `tests/unit/test_registro_portal.py`.

### Validação
- `py_compile` OK; `pytest tests/unit -q` → 35 passed; `AppTest` das páginas Aulas/Notas renderizou os novos botões/seções sem exceções. Falta validar o fluxo real no portal iSeduc (login/sessão e seletores ao vivo) e com o executável congelado.

---

## IS-036 — Fichas de Rendimento, rendimento_situacao e recuperações 🟡

### Implementação
- [x] `portal/fichas.py` + `jobs/portal_fichas.py`: baixa Fichas de Rendimento em PDF por turma/disciplina (ou todas) pelo Playwright, captura URL `report/academico` da Ficha, baixa via APIRequestContext/requests e salva em `dados/fichas_rendimento/` com `fichas_meta.json`.
- [x] `core/rendimentos.py`: parser das fichas (layout 27 colunas por coordenadas com pdfplumber, igual ao SysAva), mapa nome→RA pelo workspace, consolida em `rendimento_consolidado.json` e gera `rendimento_situacao.html` com o painel (KPIs, matriz alunos × disciplinas, detalhe por disciplina, aprovados, pendentes, recuperações).
- [x] `persistence/recuperacao.py` + `portal/registro.py::executar_registro_recuperacao`: caderno local de RPT e lançamento da coluna `1RPT/2RPT/3RPT` na aba exata **RESULTADO DO TRIMESTRE**, recalcular, reload, reler e conferir/regravar divergentes.
- [x] `app/rendimentos.py`: página **Rendimentos** (baixar fichas, andamento/log, lista de PDFs, gerar página, pré-visualizar e baixar HTML/JSON).
- [x] `app/estacao.py`: expander **♻️ Lançar recuperação (RPT) no portal** e job `--tipo recuperacao` em `jobs/portal_registro.py`.
- [x] `app/assistente.py` + `core/assistente.py`: aba **📊 Notas & Rendimentos**, comandos no chat para baixar fichas, gerar rendimento_situacao, registrar notas e lançar recuperações; guia de navegação atualizado.
- [x] Nova página **Rendimentos** na navegação principal (`app/main.py`).
- [x] Testes `tests/unit/test_rendimentos.py` e dry-run de recuperação em `test_registro_portal.py`.

### Validação
- `py_compile` OK; `pytest tests/unit -q` → 37 passed; `AppTest` de Rendimentos, Assistente e Notas sem exceções. Falta testar download real das fichas e lançamento real de notas/RPT no portal e validar visualmente a página gerada com PDFs reais.

---

## IS-038 — Importação de notas, frequência, aulas e grade do SysAva 🟢

### Implementação
- [x] `core/sysava_import.py`: localiza arquivos em pasta do SysAva ou `.zip` de backup (plugins + banco), lê SQLite (`classes`, `subjects`, `class_subjects`, `weekly_schedule`, `historico_aulas`, `student_grades`) e JSONs; mapeia turma por código/nome e disciplina por nome normalizado/sigla.
- [x] Notas (`student_scores.json`, fallback `student_grades`) → caderno local `notas_locais.json` (NM1/NM2/NM3 por trimestre).
- [x] Frequência (`student_attendance.json`) → `frequencia_sysava.json` (via `persistence/dados_sysava.py`), exibida em Aulas.
- [x] Aulas (`aulas_coletadas.json`/`historico_aulas`) → mescla sem duplicar em `aulas_registradas.json`.
- [x] Grade (`grade_horaria.json`/`weekly_schedule`) → config de grade semanal (rótulos, horários, células por turma) e atualização do horário semanal.
- [x] `app/cadastros.py`: terceira aba **🔄 Importar notas/frequência/aulas/grade do SysAva** com pasta ou upload `.zip`, seleção de partes e modo simulação.
- [x] `app/estacao.py`: visualizador da frequência importada na página Aulas.
- [x] Testes `tests/unit/test_sysava_import.py` (pasta e zip).

### Validação
- Dry-run real contra a pasta do SysAva: 2 turmas, 12 disciplinas, 25 alunos, 28 combinações turma/disciplina/trimestre de notas, 988 registros de frequência, 188 aulas e 22 slots de grade (2 turmas). `pytest tests/unit -q` → 39 passed; `AppTest` de Cadastros/Aulas sem exceções.
