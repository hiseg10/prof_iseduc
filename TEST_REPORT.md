# TEST_REPORT.md — Relatório de execuções

## Modelo de registro

```
### <data> — <issue/teste>
- **Escopo:** unit / integration / e2e / manual
- **Comando:** <comando executado>
- **Resultado:** PASSOU | FALHOU | PARCIAL
- **Resumo:** X passed, Y failed, Z skipped
- **Evidências:** caminho das screenshots/logs (sem dados sensíveis)
- **Observações:** falhas, limitações ou próximos passos
```

## Histórico

### 2026-12-15 — IS-001 (scaffold e documentação)
- **Escopo:** estruturação (sem testes automatizados ainda)
- **Resultado:** PASSOU (verificação estrutural manual)
- **Resumo:** diretórios, pacotes Python e documentação criados; nenhum código de produção ou teste executado.
- **Evidências:** `README.md`, `ARCHITECTURE.md`, `AGENTS.md`, `ISSUES.md`, `TESTING.md`, `TEST_CASES.md`.
- **Observações:** próximo passo é IS-002 (persistência) e IS-004 (sessão Playwright), com os primeiros testes unitários em `core/`.

### 2026-12-15 — IS-017 (bootloader + workspaces)
- **Escopo:** unit (workspaces) + verificação de sintaxe/importação; pendente E2E real com login manual
- **Comando:** `.\.venv\Scripts\python.exe -m pytest tests/unit -q` (ou Python do ambiente de desenvolvimento)
- **Resultado:** PARCIAL
- **Resumo:** `tests/unit/test_workspaces.py` cobre id por escola/ano/professor, normalização de disciplinas/alunos e persistência JSON; o fluxo Playwright foi validado em execução real de coleta (login programático de validação): 1 escola, 2 turmas, 11 disciplinas e 18/20 alunos. Falta testar o botão do Streamlit com login manual e salvar screenshots em `tests/screenshots/IS-017/`.
- **Evidências:** log de validação `%TEMP%/opencode/test_bootloader_real.out`, `workspaces/<id>/workspace.json` (não versionado), `artifacts/logs/bootloader_*.log`, `app/bootloader.py`.
- **Observações:** `_esperar` foi ajustado para usar `page.wait_for_timeout` (o `time.sleep` bloqueava a atualização de frames do Playwright). O bootloader usa Chrome instalado (`channel="chrome"`) com fallback para Chromium; portal pode oscilar — prever retry/timeout no E2E.

### 2026-12-15 — IS-018 (pacote de cadastros prof_iseduc ↔ SysAva)
- **Escopo:** unit (dois projetos) + integração real dry-run/export no SysAva
- **Comando:** `.\.venv\Scripts\python.exe -m pytest tests\unit -q`; `python scripts\importar_cadastros_prof_iseduc.py --file cadastros.zip`
- **Resultado:** PASSOU (dry-run/unitários)
- **Resumo:** prof_iseduc `7 passed`; SysAva `3 passed`; exportação real do SysAva gerou pacote com 3 turmas, 23 disciplinas e 67 alunos; dry-run de importação reconheceu todos como existentes (0 novos), confirmando idempotência.
- **Evidências:** `tests/unit/test_cadastros.py`, `SysAva/tests/test_cadastros_prof_iseduc.py`, log CLI (saída local).
- **Observações:** o teste de aplicação em banco zerado não foi executado para não alterar o Supabase de produção; fazer em projeto/ambiente de teste.

### 2026-12-15 — IS-019 (launcher Windows / Python 3.11)
- **Escopo:** manual/estrutural
- **Comando:** `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\setup_windows.ps1 -NoRun`
- **Resultado:** PASSOU (neste PC)
- **Resumo:** detectou Python 3.11 em `C:\Local\apps\Python\3.11.9\python.exe`, validou `.venv`, instalou dependências do requirements e detectou Google Chrome; nenhum app foi iniciado (`-NoRun`).
- **Observações:** falta testar em máquina limpa sem Python 3.11 para validar winget/instalador oficial.

### 2026-12-15 — IS-020 (telas Aulas/Notas + backup)
- **Escopo:** unit (9 passed) + compilação + validação do setup PowerShell (`-NoRun`)
- **Resultado:** PARCIAL
- **Resumo:** armazenamento de aulas/notas e geração de backup testados em `tests/unit/test_estacao_backup.py`; `scripts/setup_windows.ps1 -App estacao -NoRun` passou; app Streamlit ainda não validado visualmente e a coleta real no portal não foi executada (portal indisponível/timeout no momento do teste).
- **Evidências:** `app/estacao.py`, `portal/coleta.py`, `jobs/portal_coleta.py`, `core/backup.py`, `tests/unit/test_estacao_backup.py`.

### 2026-12-15 — IS-021 (coleta de notas em lote)
- **Escopo:** compilação + unitários
- **Resultado:** PARCIAL
- **Resumo:** `py_compile` OK e `pytest tests/unit -q` → 9 passed; implementadas opções “Todas as turmas”, “Todas as disciplinas” e “Todos os trimestres” na tela Notas, com coleta numa única sessão do portal e resumo das coletas salvas.
- **Observações:** falta validar a coleta real de todas as disciplinas/trimestres no portal.

### 2026-12-15 — IS-022 (login multi-professor / workspaces)
- **Escopo:** unit + compilação
- **Resultado:** PASSOU (unitários), pendente validação visual
- **Resumo:** `pytest tests/unit -q` → 10 passed; criados usuários locais com senha PBKDF2, autenticação, cadastro de segundo professor, seleção de workspace por professor, troca de usuário/workspace e bloqueio de coleta quando o RA logado no portal difere do professor do workspace.
- **Evidências:** `persistence/usuarios.py`, `app/auth_ui.py`, `tests/unit/test_usuarios.py`, telas `app/estacao.py`/`app/cadastros.py`/`app/bootloader.py`.
- **Observações:** falta validar no Streamlit (login/logout e troca de workspace) e coleta real.

### 2026-12-15 — IS-023 (credenciais Windows + sessão persistente)
- **Escopo:** unit + teste real do cofre
- **Resultado:** PASSOU (cofre/sessão), pendente validação visual/coleta real
- **Resumo:** `pytest tests/unit -q` → 12 passed; `keyring` WinVault salvou/leu/removeu credencial de teste; implementados `persistence/cofre.py` (keyring + fallback DPAPI), `persistence/sessoes.py` (storage_state), uso automático nas coletas e seção na barra lateral da Estação.
- **Evidências:** `persistence/cofre.py`, `persistence/sessoes.py`, `tests/unit/test_cofre_sessoes.py`; teste manual do keyring (removido após o teste).
- **Observações:** falta validar o fluxo no Streamlit e uma coleta real usando sessão salva/credenciais.

### 2026-12-15 — IS-024 (dashboard com abas e planejamento)
- **Escopo:** unit + compilação + setup PowerShell
- **Resultado:** PARCIAL
- **Resumo:** `pytest tests/unit -q` → 14 passed; `setup_windows.ps1 -App dashboard -NoRun` OK; implementadas abas Aulas, Notas, Planejamento (CRUD de planos), Consolidação (carga/registradas/faltantes) e Backup.
- **Evidências:** `app/dashboard.py`, `persistence/planejamento.py`, `core/consolidacao.py`, `tests/unit/test_dashboard_planejamento.py`.
- **Observações:** falta validação visual no Streamlit.

### 2026-12-15 — IS-025 (menu principal)
- **Escopo:** shell/PowerShell
- **Resultado:** PASSOU (renderização e opções sem efeito colateral)
- **Resumo:** menu principal renderiza apresentação, status de portas e passo a passo; opções 7 (listar cadastros) e 0 (sair) testadas.
- **Evidências:** `scripts/menu_principal.ps1`, `prof_iseduc.bat`, `prof_seduc.bat`.
- **Observações:** iniciar cada serviço abrindo janela/browser requer teste visual no Windows do professor.

### 2026-12-15 — IS-026 (horário semanal e sugestão no planejamento)
- **Escopo:** unit + compilação
- **Resultado:** PASSOU (unitários)
- **Resumo:** `pytest tests/unit -q` → 16 passed; derivado horário semanal dos registros confirmados (ignorando aguardando/excluídas) e integração de sugestão de horário no formulário de planejamento.
- **Evidências:** `core/horario.py`, `tests/unit/test_horario.py`, `persistence/workspace_data.py`, `portal/coleta.py`, `app/dashboard.py`.

### 2026-12-15 — IS-027 (app unificado + desktop shell + build)
- **Escopo:** unit + health check do shell + carregamento da UI unificada no Playwright
- **Resultado:** PARCIAL (falta build PyInstaller real)
- **Resumo:** `pytest tests/unit -q` → 16 passed; `desktop_shell.py --check` OK; `app/main.py` abriu a tela de login no Playwright sem erros de console; criados spec PyInstaller, script de build, Inno Setup e workflow GitHub Actions Windows.
- **Evidências:** `app/main.py`, `desktop_shell.py`, `prof_iseduc.spec`, `scripts/build_windows.ps1`, `.github/workflows/windows-build.yml`, `artifacts/logs/ui_check.log`.
- **Observações:** gerar o instalador/zip no CI/máquina limpa e validar `prof_iseduc.exe` e o modo cloud.

### 2026-12-15 — IS-028 (Configurações de carga horária/rótulos/grade)
- **Escopo:** unit + compilação
- **Resultado:** PASSOU (unitários)
- **Resumo:** `pytest tests/unit -q` → 17 passed; config de tipos de carga/rótulos/grade, preenchimento de rótulos com disciplina e exportação do horário semanal manual com `tipo_carga`; coleta não sobrescreve grade manual.
- **Evidências:** `persistence/grade_horaria.py`, `app/configuracoes.py`, `tests/unit/test_grade_horaria.py`.
- **Observações:** falta validação visual no Streamlit.

### 2026-12-15 — IS-029 (calendário anual, horários e ementas via PDF)
- **Escopo:** unit + compilação
- **Resultado:** PASSOU (unitários com texto sintético)
- **Resumo:** `pytest tests/unit -q` → 21 passed; extração de calendário, ementa/trimestres, segmentação por disciplina, persistência de calendário/horários/ementas e sincronização com a grade; smoke test da tela Configurações via `AppTest` sem exceções (6 abas renderizadas).
- **Evidências:** `core/pdf_planejamento.py`, `persistence/config_anual.py`, `app/configuracoes.py`, `scripts/extrair_pdfs_planejamento.py`, `tests/unit/test_pdf_planejamento.py`.
- **Observações:** falta testar com PDFs reais da SEDUC (layout pode variar) e validação visual no navegador.

### 2026-12-15 — IS-030 (calendário SEDUC 2026 + ementas curso técnico)
- **Escopo:** unit + extração em PDFs reais
- **Resultado:** PASSOU
- **Resumo:** PDF Calendário Pedagógico 2026 → 3 trimestres (19/02–17/12, 67/64/69 dias, limites 27/05, 07/09, 17/12), 17 feriados, 10 sábados letivos, sem ementa falsa; PDF Ementa 2024 Desenvolvimento de Sistemas → 23 componentes com série/CH/resumo/competências/habilidades/referências, sem calendário falso; `pytest tests/unit -q` → 23 passed.
- **Evidências:** `core/pdf_planejamento.py`, `persistence/config_anual.py`, `config/calendarios/seduc_piaui_2026.json`, `tests/unit/test_pdf_planejamento.py`, `app/configuracoes.py`.
- **Observações:** outras ementas/currículos podem variar de layout; revisar na tela antes de usar.

### 2026-12-15 — IS-031 (frequência na aula + planejamento trimestral imprimível)
- **Escopo:** unit + smoke UI (AppTest)
- **Resultado:** PASSOU
- **Resumo:** plano de aula com lista de faltas configurável (toggle e alunos incluídos em Configurações → Frequência); planejamento trimestral montado com calendário/ementas dos PDFs + planos/faltas e HTML A4 com botão imprimir; `pytest tests/unit -q` → 25 passed; `AppTest` da página Planejamento com 2 abas, multiselect e download sem exceções.
- **Evidências:** `app/dashboard.py`, `app/configuracoes.py`, `persistence/planejamento.py`, `persistence/planejamento_trimestral.py`, `core/planejamento_trimestral.py`, `config/ementas/desenvolvimento_sistemas_2024.json`, `tests/unit/test_planejamento_trimestral.py`.
- **Observações:** validar visualmente a impressão A4 no navegador/PDF e testar com workspace real; falta commit.

### 2026-12-15 — IS-032 (assistente virtual, agenda e tokens de IA)
- **Escopo:** unit + smoke UI (AppTest)
- **Resultado:** PASSOU (mocks de provedores)
- **Resumo:** guia de navegação local, parser de comandos de agenda, CRUD de compromissos, preferências/tokens via cofre (keyring/DPAPI), cliente OpenAI/DeepSeek/Gemini com mocks (payload/header corretos e Gemini sem token na URL), página Assistente com chat/gerador/agenda e página Agenda; `pytest tests/unit -q` → 30 passed; `AppTest` de Assistente, Agenda e Configurações sem exceções.
- **Evidências:** `core/assistente.py`, `persistence/assistente.py`, `persistence/agenda.py`, `persistence/cofre.py`, `app/assistente.py`, `app/agenda.py`, `app/configuracoes.py`, `app/main.py`, `tests/unit/test_assistente.py`.
- **Observações:** falta testar geração real com tokens OpenAI/DeepSeek/Gemini, validar visualmente o chat e o salvamento do plano gerado; falta commit.

### 2026-12-15 — IS-033 (instalador Windows com pasta escolhida e dados em Documentos)
- **Escopo:** build Windows + instalação/desinstalação silenciosa
- **Resultado:** PASSOU
- **Resumo:** `build_windows.ps1` gerou `dist\prof_iseduc_setup.exe` (Inno Setup 6.7.3) e zip; instalação silenciosa em pasta temporária criou atalho no Desktop e Menu Iniciar e diretórios em `Documentos\prof_iseduc`; `prof_iseduc.exe --check` do instalado → exit 0; desinstalação removeu binários e atalhos mantendo a pasta de dados.
- **Evidências:** `installer/prof_iseduc.iss`, `core/paths.py`, `app/cadastros.py`, `core/backup.py`, `scripts/build_windows.ps1`, `dist/prof_iseduc_setup.exe`.
- **Observações:** instalador não assinado (SmartScreen pode avisar).

### 2026-12-15 — IS-034 (ícone próprio)
- **Escopo:** geração de assets + build
- **Resultado:** PASSOU (geração/inspeção visual)
- **Resumo:** criado `scripts/gerar_icone.py`; gerados PNG 1024/512 e ICO multi-resolução; spec e Inno Setup configurados para usar o ícone; favicon da página Streamlit configurado.
- **Evidências:** `scripts/gerar_icone.py`, `assets/prof_iseduc.ico`, `assets/prof_iseduc.png`, `prof_iseduc.spec`, `installer/prof_iseduc.iss`, `app/main.py`.
- **Observações:** rebuild e conferência nos atalhos Windows pendentes.

### 2026-12-15 — IS-035 (registro de aulas e notas no portal)
- **Escopo:** unit + smoke UI (AppTest)
- **Resultado:** PARCIAL (sem teste real no portal)
- **Resumo:** seleção/validação de planos, matching de horário, payload/comparação de notas, caderno local e dry-runs de aulas/notas; `pytest tests/unit -q` → 35 passed; `AppTest` de Aulas/Notas sem exceções com botões de registro.
- **Evidências:** `core/registro.py`, `portal/registro.py`, `jobs/portal_registro.py`, `persistence/notas_locais.py`, `app/estacao.py`, `tests/unit/test_registro_portal.py`.
- **Observações:** seletores do portal foram adaptados dos robôs Selenium validados do SysAva; falta teste ponta a ponta no iSeduc real e rebuild do executável.

### 2026-12-15 — IS-036 (fichas de rendimento, rendimento_situacao e recuperações)
- **Escopo:** unit + smoke UI (AppTest)
- **Resultado:** PARCIAL (sem teste real no portal)
- **Resumo:** parser/geração da página rendimento_situacao com PDFs simulados, download de fichas implementado com captura da URL do relatório, caderno local de RPT e dry-run de recuperação (1RPT/2RPT/3RPT), página Rendimentos e aba Notas & Rendimentos no assistente; `pytest tests/unit -q` → 37 passed; `AppTest` de Rendimentos/Assistente/Notas sem exceções.
- **Evidências:** `core/rendimentos.py`, `portal/fichas.py`, `jobs/portal_fichas.py`, `persistence/recuperacao.py`, `portal/registro.py`, `app/rendimentos.py`, `app/estacao.py`, `app/assistente.py`, `tests/unit/test_rendimentos.py`.
- **Observações:** falta validar download real das fichas, extração com PDFs reais, lançamento de notas/RPT no portal e rebuild do executável.

### 2026-12-15 — IS-038 (importar notas/frequência/aulas/grade do SysAva)
- **Escopo:** unit + dry-run real com dados do SysAva + smoke UI (AppTest)
- **Resultado:** PASSOU
- **Resumo:** importação de `student_scores.json` (28 combinações turma/disciplina/trimestre, 25 alunos), `student_attendance.json` (988 registros), `aulas_coletadas.json` (188 aulas) e `grade_horaria.json` (22 slots, 2 turmas) em dry-run real; testes sintéticos de pasta e zip (notas → caderno local, frequência, aulas, grade/rótulos/horários); `pytest tests/unit -q` → 39 passed; `AppTest` de Cadastros/Aulas sem exceções.
- **Evidências:** `core/sysava_import.py`, `persistence/dados_sysava.py`, `app/cadastros.py`, `app/estacao.py`, `tests/unit/test_sysava_import.py`.
- **Observações:** falta validar visualmente a aba no Streamlit e a importação real gravada em um workspace de professor, além do rebuild do executável.
