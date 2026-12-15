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
