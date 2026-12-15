# AGENTS.md — Instruções para Agentes

Este arquivo vale para todo o projeto `prof_iseduc`. Leia antes de alterar qualquer arquivo.

## Objetivo do projeto

Automatizar, auditar e dar visibilidade às operações do professor no portal **iSeduc**:
registro de aulas, lançamento de notas e recuperações, raspagem/reconciliação,
download de fichas de rendimento e dashboards de acompanhamento.

## Regras de arquitetura

1. **`core/` é puro e testável.** Regras de negócio (calendário, carga de 40 aulas,
   duplicidade, sábados letivos, regras de notas, RPT, consolidação de fichas) não
   podem depender de Playwright, FastAPI, Streamlit ou SQLite.
2. **`portal/` é a única camada que fala com o iSeduc.** Toda automação de navegador
   fica atrás de uma interface explícita (`PortalISeduc`), com métodos de leitura e
   escrita separados.
3. **A UI nunca abre navegador.** Streamlit/FastAPI apenas criam jobs; a execução do
   Playwright roda em subprocesso pelo `jobs/`.
4. **Sempre reler após escrever.** Registrar aula, lançar nota ou RPT só pode ser
   considerado sucesso após releitura do portal (pós-F5/refresh) e confirmação.
5. **`persistence/` centraliza o acesso ao banco.** Nenhum SQL solto em UI, CLI ou
   automação. Use repositórios e migrações Alembic.
6. **`artifacts/` e `data/` são dados locais.** Não versionar credenciais, banco,
   logs, fichas, payloads, nomes/RA/notas/frequência de alunos.
7. **Português** na UI, nos documentos, nos comentários e nos nomes de domínio.
8. **Sem segredos no código.** Credenciais somente em `.env` local ou cofre externo.
   `.env.example` contém apenas chaves vazias/exemplos.

## Regras de domínio obrigatórias (aprendidas no iSeduc)

- **Datas de aula:** não registrar datas futuras; respeitar feriados, recessos e
  fim do ano letivo; sábados letivos usam o dia equivalente da grade; buracos no
  passado incluem `Aula Excluída Núcleo Gestor` e sábados letivos livres.
- **Duplicidade:** verificar data + horário + turma + disciplina antes de registrar.
- **Status do portal:** tratar `Aula confirmada`, `Aguardando confirmação`,
  `Aula Excluída Núcleo Gestor` e rejeições; nunca mover plano para `registradas`
  antes de confirmar que o portal realmente salvou.
- **Notas:** disciplinas mensais seguem o padrão replicado da turma; anuais são por
  trimestre. Respeitar `0 → 4`, piso 6 para AEE/Licença, lista negra/status de envio.
- **Recuperação (RPT):** mapear RM por trimestre, usar maior nota, replicar
  `1/2/3RPT` quando técnico, detectar campos `disabled` (ex.: aprovado/sem NM) e
  nunca relançar em silêncio quando houver divergência.
- **Fichas e dashboards:** PDF do portal é a fonte de leitura; consolidado JSON/HTML
  deve refletir os dados atuais.

## Protocolo de QA (obrigatório)

Seguimos [TESTING.md](TESTING.md), [TEST_CASES.md](TEST_CASES.md) e
[TEST_REPORT.md](TEST_REPORT.md):

1. Toda entrega precisa de testes unitários para regras de `core/`.
2. Integração testa repositórios e `portal/` com fixtures/mocks (sem iSeduc real).
3. E2E/Playwright só roda contra o portal real quando autorizado; em CI use mocks.
4. Falhas relevantes geram screenshot/log em `tests/screenshots` e `tests/reports`.
5. Tarefa só é concluída com testes executados e evidências registradas em
   `TEST_REPORT.md` e `ISSUES.md`.

## Fluxo de trabalho

1. Ler `ARCHITECTURE.md` e `ISSUES.md`.
2. Registrar/atualizar a ISSUE com critérios de aceite e bateria de testes.
3. Implementar respeitando as camadas.
4. Rodar `pytest` (unit/integration) e, quando aplicável, E2E.
5. Atualizar `TEST_CASES.md`/`TEST_REPORT.md` e `ISSUES.md`.
6. Nunca commitar sem pedido explícito do usuário.

## Restrições adicionais

- Não usar Selenium no projeto novo; a automação oficial é **Playwright**.
- Não criar outro ambiente virtual além de `.venv` na raiz.
- Não armazenar Base64/imagens em banco; usar arquivos em `artifacts/`.
- Mudanças que afetem regras já testadas exigem teste de regressão.
