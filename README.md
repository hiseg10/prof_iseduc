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

## Aplicação unificada e versão desktop

**Configurações:** página do app unificado com:
  - **Calendário anual:** ano letivo, início/fim, trimestres (início/fim/limite iSeduc/dias letivos), feriados/recessos e sábados letivos — editável ou importado dos PDFs anuais da SEDUC. O calendário oficial SEDUC/PI **2026** já vem pré-configurado em `config/calendarios/seduc_piaui_2026.json` como padrão para novos workspaces.
  - **Horários das aulas:** faixas diárias da escola (início/fim, tipo Aula ou Intervalo) que sincronizam automaticamente os horários da grade semanal.
  - **Ementas:** importa PDFs de planejamento/ementa da SEDUC (upload múltiplo) e extrai por `Componente curricular:` (série, carga horária, EMENTA, competências, habilidades, referências) ou seções EMENTA/OBJETIVOS/CONTEÚDOS/UNIDADES/AVALIAÇÃO/CRONOGRAMA quando existirem; cada disciplina pode ser revisada/editada. As 23 ementas do curso técnico integrado em Desenvolvimento de Sistemas (2024) já vêm empacotadas em `config/ementas/desenvolvimento_sistemas_2024.json` como padrão.
  - **Frequência:** ativa/desativa a lista de faltas nas aulas individuais e escolhe quais alunos de cada turma aparecem na lista de frequência.
  - **Planejamento (página):** aba **Aula individual** com plano + frequência/lista de faltas (multiselect de ausentes, salva RAs/nomes no plano) e aba **Planejamento trimestral** quase pronta com dados do calendário/ementas dos PDFs (período, dias letivos, limite iSeduc, feriados/sábados letivos, ementa/objetivos/referências, planos do trimestre e faltas), com campos editáveis salvos e download HTML A4 com botão **Imprimir / Salvar em PDF** para entregar à coordenação.
  - **🤖 IA / Assistente:** escolha provedor/modelo padrão e salve os API tokens da **OpenAI**, **DeepSeek** e **Gemini**. Os tokens ficam protegidos no Windows via `keyring` (Credential Manager) ou DPAPI (`data/cofre_dpapi/`), nunca em texto puro; há botão para testar a conexão.

## Assistente virtual e Agenda

- **Assistente (não invasivo):** página própria no menu lateral; só responde quando o professor pergunta. Ajuda a **navegar no app** (guia local), responde sobre a **agenda** e permite **gerar planos de aula** com IA (ou modelo básico offline).
  - **💬 Conversar:** chat com histórico da sessão; comandos de agenda em linguagem natural (ex.: \"agendar reunião dia 20/12 às 14h\", \"ver minha agenda\"); respostas de navegação sem custo de API; perguntas livres usam o provedor/token configurado.
  - **📝 Gerar plano de aula:** escolhe turma/disciplina/trimestre/data/aula/tema, usa a ementa e o calendário dos PDFs como base, gera o plano (OpenAI/DeepSeek/Gemini), permite editar, baixar `.md` e salvar na fila do Planejamento com o texto detalhado.
  - **📅 Agenda:** próximos compromissos e agendamento rápido; a página **Agenda** no menu tem CRUD completo (concluir, reabrir, remover).
- **Agenda de Compromissos:** armazenada localmente por professor (`data/agenda/<professor>.json`), com data, hora, título, observações, status e origem (manual/assistente).

## Registro no portal iSeduc (aulas e notas)

- **Aulas → Registrar planos de aula no portal:** lista os planos da fila do Planejamento (status **Pronto** marcados por padrão; pendentes selecionáveis). Para cada plano o robô abre o card da turma/disciplina, evita duplicidade pela data/horário, preenche **Tipo de Aula**, **Data**, **Horário** (com matching flexível), **Conteúdo**, **Estratégia**, marca a **lista de faltas** na aba Frequência, avança pelas abas e finaliza o registro. Ao concluir, o plano vira **Registrado** (com `registrado_em`). Há opção de simulação (dry-run) e log em `data/registro_status.json`/`artifacts/logs`.
- **Notas → Lançar / atualizar notas no portal:** tabela editável por turma/disciplina/trimestre com colunas `NM1`, `NM2`, `NM3` (pré-preenchida com o caderno local ou última coleta/lista de alunos). Salva no caderno local (`data/notas_locais.json` no workspace), envia as notas ao portal, clica em **Recalcular Média**, recarrega a página e confere as notas relidas (divergências são reportadas). Também há simulação (dry-run).
- **Notas → ♻️ Lançar recuperação (RPT) no portal:** tabela local por trimestre (`recuperacoes_locais.json`), grava a coluna `1RPT`/`2RPT`/`3RPT` na aba **RESULTADO DO TRIMESTRE**, recalcula a média, recarrega e confere. Suporta simulação.
- **Rendimentos:** nova página no menu. Baixa as **Fichas de Rendimento** (PDFs) do portal por turma/disciplina (ou todas), salva em `dados/fichas_rendimento/` do workspace com metadados, e gera **`rendimento_situacao.html` + `rendimento_consolidado.json`** com o mesmo painel do SysAva (visão geral alunos × disciplinas, detalhe por disciplina, aprovados, pendentes e recuperações RPT), com pré-visualização e download.
- **Assistente:** além de navegação/planos/agenda, o chat entende comandos como “baixar fichas de rendimento”, “gerar rendimento_situacao”, “registrar notas de [disciplina] 1º trimestre” e “lançar recuperação de [disciplina] 2º trimestre”. A aba **📊 Notas & Rendimentos** reúne botões para baixar fichas, gerar a página, acionar o bot de notas e de recuperação.

## Importar dados do SysAva

Em **Cadastros → 🔄 Importar notas/frequência/aulas/grade do SysAva** é possível trazer os dados pedagógicos do SysAva para o workspace ativo, informando a pasta do SysAva (raiz, `data/` ou pasta de backup) ou enviando um `.zip` de backup (ex.: gerado por `backup_ano_2026.py`, contendo `plugins/` e `banco/`):

- **Notas** (`student_scores.json`, fallback `student_grades`): viram caderno local em **Notas** (NM1/NM2/NM3 por turma/disciplina/trimestre), prontas para revisão e envio ao portal.
- **Frequência** (`student_attendance.json`): normalizada em `frequencia_sysava.json` e exibida em **Aulas → 📋 Frequência importada do SysAva**.
- **Aulas** (`aulas_coletadas.json` ou `historico_aulas`): mescladas (sem duplicar) em `aulas_registradas.json`.
- **Grade horária** (`grade_horaria.json` ou `weekly_schedule`): importada para Configurações → Grade semanal (rótulos, horários e células por turma; siglas conhecidas são associadas às disciplinas).
- Há opção **Apenas analisar (simulação)** para ver as contagens antes de gravar.
- Os jobs rodam em subprocesso (`jobs/portal_registro.py`, também suportado no executável congelado via `--run-module`) e usam a mesma sessão/credenciais do portal do workspace.
- **Tipos de carga** por disciplina (`anual`/`mensal`), **rótulos** da grade, **grade semanal** por turma e preenchimento dos rótulos selecionados com a disciplina;
- gera o horário semanal efetivo para o Planejamento/Dashboard e planos pendentes de uma semana.

Também existe o CLI:
```powershell
.\.venv\Scripts\python.exe scripts\extrair_pdfs_planejamento.py --pasta data\pdfs_planejamento
.\.venv\Scripts\python.exe scripts\extrair_pdfs_planejamento.py --arquivo calendario.pdf --workspace-id <id> --apply
```

Agora todas as telas ficam em **um único app Streamlit** (`app/main.py`) com navegação lateral:
**Início, Bootloader, Aulas, Notas, Planejamento, Consolidação, Configurações, Cadastros e Backup**.

- **Desktop (recomendado):** `run_desktop.bat` (ou opção `[9]` no menu principal) sobe o backend unificado oculto e abre uma **janela única** com `pywebview` (WebView2/Edge). No build empacotado, o professor só executa `prof_iseduc.exe`.
- **Build Windows:** `scripts/build_windows.ps1` (ou clique duplo em **`build.bat`**) → PyInstaller (`prof_iseduc.spec`) gera `dist/prof_iseduc/prof_iseduc.exe` + `dist/prof_iseduc_windows.zip`; em seguida usa o **Inno Setup** (`ISCC.exe`, instalado em `%LOCALAPPDATA%\Programs\Inno Setup 6` ou `Program Files`) para gerar `dist/prof_iseduc_setup.exe` com janela de instalação. O GitHub Actions `.github/workflows/windows-build.yml` roda testes e publica o zip como artifact.
- **Assinatura Authenticode (opcional):** para reduzir alerta do SmartScreen em máquinas da escola, crie um certificado em `scripts\criar_certificado_assinatura.ps1` (`-InstalarConfianca` nas máquinas do laboratório) e rode `scripts\build_windows.ps1 -SignPfx certs\codesign.pfx` (ou `-SignThumbprint <thumbprint>`) com a senha do PFX em `CODE_SIGN_PFX_PASSWORD`. Para distribuição externa, use certificado OV/EV real. `certs/`, `*.pfx` e `*.cer` são ignorados pelo Git.
- **Instalador (setup):** o assistente do Inno Setup deixa o professor escolher a pasta de instalação do programa e cria atalhos no **Menu Iniciar** e na **Área de Trabalho** (tarefas desmarcáveis). Os dados do professor ficam em **`Documentos\prof_iseduc`** (fora da pasta do programa): `data/`, `workspaces/`, `backups/`, `troca_sysava/` e `artifacts/`. A pasta `Documentos\prof_iseduc\troca_sysava` é usada para exportar/importar pacotes de cadastros com o SysAva diretamente pela página Cadastros (além do upload/download normal).
- **Ícone:** `assets/prof_iseduc.ico` / `.png` (gerado por `scripts/gerar_icone.py`, inspirado no logo iSEDUC Escola: fundo verde, livro azul/amarelo com estrela e texto “Prof. iSEDUC”). É aplicado no executável, no setup, nos atalhos e como favicon da página Streamlit.
- **Modo nuvem:** defina `PROF_ISEDUC_MODE=cloud` (env ou secrets). A mesma navegação/abas funciona, mas as ações de automação do portal (Bootloader, coleta de aulas/notas) ficam bloqueadas com aviso para usar o desktop.
- Os launchers antigos (`run_bootloader.bat`, `run_estacao.bat`, `run_dashboard.bat`, `run_cadastros.bat`) continuam existindo para desenvolvimento/diagnóstico, mas o uso normal é o app unificado.

## Menu principal (passo a passo)

Execute **`prof_iseduc.bat`** (ou o alias `prof_seduc.bat`). Ele abre um menu de apresentação com:

1. **Passo 1 — Bootloader inicial** (`http://localhost:8520`): login no iSeduc, coleta professor/escola/turmas/disciplinas/alunos, workspace e conta local.
2. **Passo 2 — Estação de Trabalho** (`http://localhost:8522`): Aulas (coleta registros no portal), Notas (coleta simples/lote) e Backup.
3. **Passo 3 — Dashboard** (`http://localhost:8523`): abas Aulas, Notas, Planejamento, Consolidação e Backup.
4. **Passo 4 — Cadastros** (`http://localhost:8521`): exportar/importar cadastros com o SysAva.
5. Verificar/preparar ambiente (Python 3.11, `.venv`, dependências).
6. Abrir os links dos serviços (mostra ONLINE/parado por porta).
7. Ver workspaces e professores cadastrados.
0. Sair.

O menu também inicia cada serviço em uma nova janela (via `scripts\setup_windows.ps1`), reaproveitando Python 3.11/ambiente já configurado.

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

## Dashboard (visão consolidada)

Execute `run_dashboard.bat` (porta 8523) para a página com abas:

- **📚 Aulas:** métricas e filtros dos registros de aulas coletados no portal.
- **📝 Notas:** resumo dos snapshots de notas por turma/disciplina/trimestre e visualização da tabela.
- **🗓️ Planejamento:** cadastro/edição de planos de aula para registro no portal (`pendente`, `pronto`, `registrado`), com fila, filtros e troca de status. Quando o **horário semanal** já foi derivado das aulas coletadas (`workspaces/<id>/dados/horario_semanal.json`), o formulário sugere os horários da turma/disciplina para o dia da semana escolhido.
- **📊 Consolidação:** carga × registradas × prontas × pendentes × faltantes por turma/disciplina, avanço e gráfico.
- **💾 Backup:** geração/download do backup de final de ano dos workspaces do professor.

## Cadastros (importar / exportar com o SysAva)

- **prof_iseduc:** execute `run_cadastros.bat` (ou `streamlit run app\cadastros.py --server.port 8521`) para baixar o pacote `.zip` de cadastros do workspace ou importar um pacote para um workspace.
- **SysAva:** em **Admin → Configuração → Importar / Exportar Cadastros (prof_iseduc)** faça upload do `.zip`, veja a prévia/dry-run e aplique; também é possível exportar os cadastros atuais do SysAva no mesmo formato.
- **CLI SysAva:** `python scripts/importar_cadastros_prof_iseduc.py --file cadastros.zip` (dry-run) e `--apply` para gravar.
- O pacote contém `cadastros.json`, `manifest.json` e CSVs (escola, professor, turmas, disciplinas, alunos, matrículas), sem notas nem credenciais.

## Estação de trabalho (Aulas, Notas e Backup)

Execute `run_estacao.bat` (porta 8522; usa o mesmo `.venv`/setup automático):

- **Login local / múltiplos professores:** a Estação e a tela de Cadastros pedem login com **usuário e senha locais individuais** (PBKDF2 com salt em `data/usuarios.json`). O primeiro acesso cria a conta do professor (administrador); o administrador pode cadastrar outros professores na barra lateral. Cada professor vê e transita apenas pelos **workspaces vinculados ao seu RA/nome**; a barra lateral permite trocar de workspace ativo e “Sair / trocar professor”.
- **Bootloader:** ao finalizar a coleta, oferece criar a conta local individual do professor encontrado no portal (nome/RA preenchidos), para depois entrar na Estação.
- **Coleta no portal:** ao coletar aulas/notas, o login manual no iSeduc precisa ser do mesmo professor (RA) do workspace ativo; login de outro professor é bloqueado com aviso.
- **Credenciais e sessão do portal (Windows):** na barra lateral da Estação, em “Credenciais / sessão do portal”, o professor pode salvar/remover suas credenciais do iSeduc no **Windows Credential Manager** (`keyring`; fallback DPAPI do Windows) e limpar a sessão salva. A sessão do Playwright (`storage_state`) é salva automaticamente após o login e reutilizada nas coletas; se expirar, o robô usa as credenciais salvas no Windows ou cai para login manual.

- **Aulas:** botão para coletar os registros de aulas no portal iSeduc (janela de login manual), filtros por turma/disciplina/status e visualização dos registros salvos em `workspaces/<id>/dados/aulas_registradas.json`.
- **Notas:** seleção de turma (ou **Todas as turmas**), disciplina (ou **Todas as disciplinas**) e trimestre (ou **Todos os trimestres**), botão para coletar as notas no portal numa única sessão de login e visualização das tabelas coletadas (`workspaces/<id>/dados/notas_portal.json`). Use “Todas as disciplinas” + “Todos os trimestres” para o backup completo de notas.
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
