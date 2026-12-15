# TESTING.md — Protocolo obrigatório de testes

## Regra principal

> Uma tarefa só é considerada concluída quando os testes obrigatórios forem
> executados, os resultados registrados e as evidências armazenadas.

**Não** declarar sucesso apenas porque o código foi escrito ou porque o teste
"deveria" passar.

## Ferramentas

- **pytest** para unitários e integração
- **Playwright** (`pytest-playwright` ou script assíncrono) para E2E/evidências
- **pytest-cov** para cobertura (opcional no início, meta crescente)
- SQLite temporário em testes (nunca o banco de produção)
- Fixtures HTML/JSON do portal em `tests/fixtures/` (sem dados reais de alunos)

## Classificação dos testes

| Categoria | O que verifica | Onde |
|---|---|---|
| Unitário | Regras puras em `core/` | `tests/unit/` |
| Integração | Repositórios, jobs, parser de PDF, mocks do portal | `tests/integration/` |
| E2E | Fluxo completo da UI/CLI/portal (real ou mock) | `tests/e2e/` |
| Visual | Elementos esperados na tela | `tests/e2e/` + screenshot |
| Regressão | Mudança não quebra fluxo já validado | `tests/` |
| Exceções | Erros, timeouts, bloqueios, dados inválidos | `tests/unit` e `integration` |

## Regras por camada

### `core/`
- Toda regra precisa de teste unitário determinístico, sem rede/browser/banco.
- Casos obrigatórios: limites, datas (feriado, sábado letivo, futuro), `0→4`,
  piso 6, duplicidade, mensal × anual, replicação de RPT, RM sem nota, etc.

### `portal/`
- Nunca depender do iSeduc real em teste automatizado de CI.
- Usar fixtures (HTML/JSON salvos) e um `FakePortalISeduc` para integração.
- Testes E2E reais só com autorização explícita e credenciais locais; sempre
  com screenshot em antes/depois e log em `tests/reports/`.

### `jobs/`
- Testar criação, execução em subprocesso, timeout, falha, retomada e idempotência.
- Verificar que logs não contêm credenciais.

### `persistence/`
- Testes de migração (upgrade/downgrade) em SQLite temporário.
- Repositórios: CRUD, unicidade/duplicidade, consultas de consolidação.

## Evidências obrigatórias

Para tarefas com automação/UI:

- [ ] Screenshot da tela inicial/contexto
- [ ] Screenshot do preenchimento ou estado intermediário
- [ ] Screenshot do resultado final
- [ ] Screenshot/log de erro (quando houver)
- [ ] Relatório de execução em `TEST_REPORT.md`

Salvar em `tests/screenshots/<issue>/` (ou `tests/reports/`); nunca commitar
dados sensíveis (RA/nome/nota de aluno) — usar máscara ou fixture fictícia.

## Comandos

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit tests/integration -q
.\.venv\Scripts\python.exe -m pytest tests/e2e -q            # apenas com autorização
.\.venv\Scripts\python.exe -m pytest --cov=core --cov=jobs -q
```

## Fluxo em caso de falha

1. Registrar falha em `TEST_REPORT.md` com saída resumida e evidência.
2. Abrir/atualizar issue em `ISSUES.md` (status 🔴/🟡).
3. Corrigir e repetir os testes até passar (limite de tentativas definido na issue).
4. Nunca ocultar erro ou marcar teste como "skip" sem justificativa registrada.
