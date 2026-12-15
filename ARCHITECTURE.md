# Arquitetura — prof_iseduc

## 1. Contexto e objetivos

O portal iSeduc é a fonte de verdade de aulas registradas, notas e fichas, mas sua
interface é lenta, sem API pública e com regras implícitas (status de confirmação,
exclusões pelo gestor, bloqueios de RPT, sábados letivos etc.). O `prof_iseduc`
centraliza o trabalho do professor em um sistema local com:

- planejamento e registro em lote de aulas;
- lançamento e conferência de notas e recuperações;
- raspagem/reconciliação dos registros do portal;
- leitura das fichas de rendimento;
- painéis de acompanhamento e pendências.

**Princípio:** local-first, um único professor/PC, SQLite, browser visível. A
arquitetura permite trocar SQLite por Postgres/Supabase e Streamlit por outra UI
sem mexer em `core/` ou `portal/`.

## 2. Visão em camadas

```
+--------------------------------------------------------------+
| app/ (Streamlit)          api/ (FastAPI)       cli/ (Typer)  |
|  Dashboards, fila, formulários   endpoints locais   operações |
+------------------------------+-------------------------------+
                               |
                       jobs/ (subprocesso, fila, logs)
                               |
               +---------------+---------------+
               |                               |
        portal/ (Playwright)            core/ (regras puras)
        sessão, aulas, notas,           calendário, planejamento,
        RPT, raspagem, fichas           notas, recuperação, fichas
               |                               |
               +---------------+---------------+
                               |
                 persistence/ (SQLAlchemy + Alembic)
                               |
                     data/prof_iseduc.db (SQLite)
                               |
        artifacts/ (planos .txt, logs, fichas PDF, payloads JSON)
```

### Dependências permitidas

- `app/`, `api/`, `cli/` → `jobs/`, `core/`, `persistence/`
- `jobs/` → `portal/`, `core/`, `persistence/`
- `portal/` → `core/` (apenas tipos/validações) e contratos de persistência
- `core/` → nada de infraestrutura (apenas stdlib e Pydantic)
- `persistence/` → modelos e banco; não conhece UI/portal

## 3. Módulos

### `core/`

| Módulo | Responsabilidade |
|---|---|
| `calendario.py` | Feriados, recesso, janela anual, sábados letivos e dia equivalente, `não futuro`, buracos no passado |
| `planejamento.py` | Carga (40h), planos pendentes/prontos/registrados, duplicidade, status do portal, aula excluída pelo gestor |
| `notas.py` | NM1/NM2/NM3 por trimestre, disciplina mensal × anual, regras `0→4`, piso 6, lista negra/status, payload RA→colunas |
| `recuperacao.py` | RM → RPT, trimestre, maior nota, replicação 1/2/3RPT, bloqueios (aprovado/sem NM) |
| `fichas.py` | Consolidação do rendimento (T1/T2/T3, MT, RPT, MTF, MA/MAF/RF), situação |
| `modelos.py` | Tipos Pydantic compartilhados (Aluno, Aula, Nota, Payload, Resultado) |

### `portal/` — interface `PortalISeduc`

Contrato mínimo (implementação Playwright):

```python
class PortalISeduc(Protocol):
    def abrir(self) -> None: ...
    def fechar(self) -> None: ...
    def listar_turmas(self) -> list[Turma]: ...
    def listar_disciplinas(self, turma: Turma) -> list[Disciplina]: ...
    def listar_aulas(self, turma: Turma, disciplina: Disciplina) -> list[RegistroAula]: ...
    def registrar_aula(self, plano: PlanoAula) -> ResultadoRegistro: ...
    def ler_notas(self, turma, disciplina, trimestre) -> dict[str, Nota]: ...
    def lancar_notas(self, turma, disciplina, trimestre, payload) -> ResultadoLancamento: ...
    def ler_resultado(self, turma, disciplina, trimestre) -> dict[str, Resultado]: ...
    def lancar_rpt(self, turma, disciplina, trimestre, payload) -> ResultadoLancamento: ...
    def baixar_ficha(self, turma, disciplina, destino: Path) -> Path: ...
```

- `sessao.py`: login, seleção de perfil, iframes, timeout/retry, storage state opcional.
- `aulas.py`: abrir card, adicionar aula, preencher 5 abas, salvar, ler e conferir.
- `notas.py`: navegar em Notas, escrever NM/RPT, recalcular médias, F5 e reler.
- `raspagem.py`: percorrer cards e coletar registros de aula por status.
- `fichas.py`: acionar relatório em PDF e salvar em `artifacts/fichas/`.

### `jobs/`

- Fila persistida em `jobs` (SQLite) com status: `queued`, `running`, `done`, `failed`, `cancelled`.
- Executor dispara **subprocesso Python** por job (nunca dentro do Streamlit).
- Cada job grava log em `artifacts/logs/<job_id>.log` e evidências em caso de falha.
- **Idempotência:** chave única por operação (ex.: turma+disciplina+data+horário).
- **Retomada:** jobs em lote informam progresso e permitem repetir apenas falhas.

### `persistence/`

- SQLAlchemy 2 + Alembic; SQLite em `data/prof_iseduc.db` (WAL).
- Repositórios para: turmas, disciplinas, alunos/matrículas, aulas, planejamento,
  histórico de aulas, calendário, horários, avaliações, submissões, notas e exceções.
- Backup antes de migrações; exportação em JSON/CSV sob demanda.

## 4. Fluxos principais

### 4.0 Bootloader e workspaces (estação zerada)

- A UI (`app/bootloader.py`) começa sem workspaces e oferece o botão
  **Conectar ao portal iSeduc**.
- O botão cria um job em subprocesso (`jobs/portal_bootstrap.py`) que abre uma
  janela visível do Playwright no login do portal. O professor digita a
  credencial; o robô detecta o login, seleciona o perfil de professor e lê:
  - nome, RA e perfil do professor; ano letivo;
  - escolas da página Entidades (nome, id da entidade, INEP, contato);
  - cards de turma/disciplina do iframe `listagem-turmas`;
  - alunos visíveis na tela de Notas (RA + nome) de cada turma.
- **Um workspace por escola/ano/professor** em
  `workspaces/<workspace_id>/workspace.json` (id = ano + INEP/entidade + RA do
  professor). Assim duas escolas ou transferência no meio do ano ficam
  separadas; a estação lista os workspaces salvos.
- O JSON guarda snapshot inicial (`professor`, `escola`, `portal` com ids da
  URL do iframe, `turmas` com disciplinas e alunos, `disciplinas` únicas,
  timestamps e `origem`). Persistência SQLite por workspace virá na evolução.

### 4.0.1 Importação/exportação de cadastros (prof_iseduc ↔ SysAva)

- Pacote canônico versionado (`tipo=cadastros_prof_iseduc`, `schema_version=1`) com escola, professor, turmas, disciplinas e alunos (RA + nome), sem notas/credenciais.
- `prof_iseduc/core/cadastros.py`: monta/valida, gera `.zip` (`cadastros.json`, `manifest.json`, CSVs), lê `.zip`/`.json` e funde pacote em workspace.
- `prof_iseduc/app/cadastros.py`: sessão Streamlit de exportação/importação (porta 8521).
- `SysAva/services/cadastros_prof_iseduc.py`: valida, faz dry-run/diff e importa usando as funções de `services.database` (escola → turmas → disciplinas → alunos/matrículas; professor opcional), de forma idempotente.
- `SysAva/views/admin.py`: bloco **Importar / Exportar Cadastros (prof_iseduc)** com upload, prévia e exportação do estado atual.
- `SysAva/scripts/importar_cadastros_prof_iseduc.py`: CLI com dry-run padrão e `--apply`.

### 4.1 Registrar aulas

1. UI/CLI envia plano(s) para a fila.
2. `core/planejamento` valida data (não futura), feriado, sábado letivo/equivalente,
   duplicidade e regra da carga.
3. Worker abre o portal, navega até turma/disciplina, verifica duplicidade, preenche
   formulário, salva e relê a linha.
4. Só com persistência confirmada o plano é movido para `artifacts/aulas/registradas/`;
   caso o portal deixe `Aguardando confirmação`, o status é registrado separadamente.
5. Falha → plano permanece em `pendentes/`, log e screenshot são gerados.

### 4.2 Lançar notas (NM)

1. Usuário gera payload (RA → NM1/NM2/NM3) na UI/CLI.
2. `core/notas` aplica regras (mensal/anual, `0→4`, piso, bloqueados) e valida.
3. Worker grava no trimestre correspondente; para mensal replica o padrão da turma.
4. Após salvar, recarrega e compara cada célula; divergência tenta novamente e reporta.

### 4.3 Lançar recuperação (RPT)

1. `core/recuperacao` lê RM, escolhe trimestre/maior nota, decide replicação.
2. Worker abre aba `RESULTADO DO Xº TRIMESTRE`, verifica se o campo está habilitado.
3. Campo `disabled` → registra bloqueio (ex.: aprovado/sem NM) sem forçar.
4. Salva, recarrega e confere RPT/MTF; divergência é reportada.

### 4.4.1 Coleta de aulas/notas e backup anual (estação)

- `app/estacao.py` (porta 8522) reúne as telas **Aulas**, **Notas** e **Backup**.
- `jobs/portal_coleta.py` roda a coleta em subprocesso; `portal/coleta.py` usa Playwright
  (login manual) para ler `Registro de aulas` e a tabela de `Notas` do trimestre.
- Dados coletados por workspace em `workspaces/<id>/dados/aulas_registradas.json` e
  `notas_portal.json` (`persistence/workspace_data.py`).
- `core/backup.py` gera `backups/backup_prof_iseduc_<timestamp>.zip` com manifesto,
  workspaces e dados coletados (exclui `.env`/credenciais).

### 4.4.2 Dashboard e planejamento de aulas

- `app/dashboard.py` (porta 8523) reúne abas **Aulas**, **Notas**, **Planejamento**, **Consolidação** e **Backup**.
- `persistence/planejamento.py`: fila de planos por workspace (`workspaces/<id>/dados/planejamento.json`) com status `pendente`/`pronto`/`registrado`, inclusão, troca de status e remoção.
- `core/consolidacao.py`: calcula carga × registradas (confirmadas/aguardando/excluídas) × prontas/pendentes × faltantes por turma/disciplina.
- O dashboard usa o login local, o workspace ativo e as credenciais/sessão do portal (mesma barra lateral da Estação).

### 4.4 Raspagem e fichas

1. Worker percorre cards e salva registros de aula (status inclusos).
2. Reconciliação compara portal × base local e expõe faltantes, órfãs, buracos e
   exclusões pelo gestor.
3. Download de ficha gera PDF em `artifacts/fichas/`; parser consolida JSON/HTML
   para o dashboard `rendimento_situacao`.

## 5. Modelo de dados (inicial)

- `classes` (turmas), `subjects` (disciplinas), `class_subjects`, `students`, `enrollments`
- `lessons`, `planning` (fila), `artifact_files` (controle de planos), `lesson_history`
- `calendar_events`, `schedules`, `blocked_dates`
- `assessments`, `submissions`, `grades`
- `student_exceptions` (blacklist/status/piso)
- `jobs`, `audit_log`, `settings`

## 6. Segurança e privacidade

- Credenciais apenas em `.env` local (ou cofre do SO); nunca em logs.
- `data/`, `artifacts/` e `tests/screenshots` fora do Git (dados de alunos).
- Logs mascaram RA/nome quando exportados; acesso restrito ao PC do professor.
- Backup periódico do SQLite (antes de migração e sob demanda).

## 7. Implantação

- **Alvo:** Windows local do professor; `.venv` na raiz; Playwright Chromium.
- Entrada: `run.bat` ou `python -m app.main` (Streamlit) + API/worker local.
- Futuro multiusuário: trocar SQLite por Postgres/Supabase e substituir UI sem
  alterar `core/` nem contrato `PortalISeduc`.

## 8. Roadmap de entrega

1. **Base:** config, banco, migrações, logging, CLI, job runner.
2. **Leitura:** sessão Playwright + raspagem de aulas + download/parse de fichas + dashboard.
3. **Escrita de aulas:** validação de calendário/buracos/duplicidade + registro em lote.
4. **Notas:** NM e regras (mensal/anual, 0→4, piso, blacklist).
5. **Recuperação:** RPT/RM, replicação e bloqueios.
6. **UI completa + QA/E2E + documentação de uso.**

## 9. Reaproveitamento do SysAva

Referência de comportamento (não dependência): `D:\Florestan\Apps\SysAva`
(`apps/bots/registrar_aulas.py`, `registrar_notas.py`, `bot_raspagem.py`,
`scripts/baixar_ficha_rendimento.py`, `gerar_dashboard_fichas.py`,
`apps/planejamento_registro/core/`). O novo projeto deve **reimplementar** as
regras em `core/` testável, usando Playwright na camada `portal/`.
