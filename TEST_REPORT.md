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
