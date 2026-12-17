# TEST_CASES.md — Cenários e casos de teste

> Casos iniciais planejados. Serão expandidos conforme cada issue for implementada.

## Convenções

- **ID:** `TC-<área>-NNN`
- **Prioridade:** P0 (crítico), P1 (alto), P2 (normal)
- **Tipo:** unit / integration / e2e / regression

## 1. Calendário e datas (core/calendario)

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-CAL-001 | Data de aula posterior a hoje | Rejeitada ("não pode futuro") | unit | P0 |
| TC-CAL-002 | Data em feriado/recesso/exame | Rejeitada ou sinalizada conforme regra | unit | P0 |
| TC-CAL-003 | Sábado letivo com dia equivalente da disciplina | Aceito com horário do dia equivalente | unit | P0 |
| TC-CAL-004 | Sábado comum (sem letivo) | Rejeitado | unit | P0 |
| TC-CAL-005 | Cálculo de buracos no passado | Lista `Aula Excluída Núcleo Gestor` e sábados letivos sem registro | unit | P0 |
| TC-CAL-006 | Início/fim do ano letivo | Respeitados os limites da janela anual | unit | P1 |

## 2. Planejamento e carga (core/planejamento)

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-PLN-001 | Carga 40: registradas + prontas + pendentes | `faltantes = max(0, carga - soma)` | unit | P0 |
| TC-PLN-002 | Plano duplicado (mesma data + horário + turma + disciplina) | Bloqueado/avisado | unit | P0 |
| TC-PLN-003 | Excesso de planos além da carga | Sinalizado como excedente | unit | P1 |
| TC-PLN-004 | Status `Aguardando confirmação` | Não conta como confirmada; alerta gerado | unit | P0 |
| TC-PLN-005 | Registro local sem correspondência no portal | Detectado na reconciliação | integration | P1 |

## 3. Portal — sessão e aulas (portal/)

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-POR-001 | Login com credenciais válidas | Entra no iframe de listagem | e2e/mock | P0 |
| TC-POR-002 | Timeout/portal lento no login | Retry controlado e erro claro | integration | P1 |
| TC-POR-003 | Registro de aula feliz (5 abas + frequência) | Aula salva e relida no portal | e2e real (autorizado) | P0 |
| TC-POR-004 | Registro em data futura | Bloqueado antes de abrir o formulário | unit/integration | P0 |
| TC-POR-005 | Registro em sábado letivo | Permitido com horário equivalente | integration | P0 |
| TC-POR-006 | Registro em aula excluída pelo gestor | Identificado como buraco; regra de preenchimento validada | integration | P1 |
| TC-POR-007 | Portal deixa status `Aguardando confirmação` | Plano não vai para `registradas` como confirmado; status registrado | integration | P0 |
| TC-POR-008 | Falha no meio do lote (ex.: aba Plano de Aula) | Plano permanece pendente; log + screenshot; retomada só dos falhos | integration | P0 |
| TC-POR-009 | Duplicidade detectada pelo portal | Pula sem criar registro duplicado | integration | P0 |

## 4. Notas (core/notas + portal/)

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-NOT-001 | Payload válido NM1/NM2/NM3 por RA | Formato normalizado e válido | unit | P0 |
| TC-NOT-002 | Nota fora de 0..10 / inválida | Rejeitada | unit | P0 |
| TC-NOT-003 | Regra `0 → 4` | Zeros elegíveis viram 4 | unit | P0 |
| TC-NOT-004 | Aluno AEE/Licença com nota < 6 | Piso 6 aplicado (se nota do portal < 6) | unit | P0 |
| TC-NOT-005 | Aluno Transferido/Fora do portal | Removido do payload | unit | P0 |
| TC-NOT-006 | Disciplina mensal | Mesmo conjunto replicado nos 3 trimestres | unit | P0 |
| TC-NOT-007 | Disciplina anual | Valores independentes por trimestre | unit | P0 |
| TC-NOT-008 | Lançamento real de NM e releitura pós-F5 | Células conferem; divergência regravada/reportada | e2e real | P0 |

## 5. Recuperação (core/recuperacao + portal/)

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-REC-001 | RM específica de T1/T2/T3 | Escolhida pelo trimestre correto | unit | P0 |
| TC-REC-002 | Várias RM no mesmo trimestre | Usa a maior nota | unit | P0 |
| TC-REC-003 | Disciplina técnica + `replicar` | Gera 1/2/3RPT | unit | P0 |
| TC-REC-004 | Campo RPT `disabled` (aprovado/sem NM) | Registra bloqueio e não insiste | integration | P0 |
| TC-REC-005 | RPT não persiste após F5 | Regrava divergentes; se persistir, alerta manual | e2e real | P0 |

## 6. Fichas e dashboards (core/fichas + scripts)

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-FIC-001 | PDF de ficha com layout iSeduc | Extrai T1/T2/T3, MT, RPT, MTF e situação | integration | P0 |
| TC-FIC-002 | PDF de turma com aluno em branco/sem nota | Representa `None` corretamente | unit | P1 |
| TC-FIC-003 | Consolidação JSON/HTML | Gera `rendimento_consolidado.json` e `rendimento_situacao.html` | integration | P0 |
| TC-FIC-004 | Atualização após mudança de nota | Relatório reflete o novo valor | integration | P1 |

## 7. Jobs e infraestrutura

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-JOB-001 | Job em subprocesso | Status transita `queued → running → done` | integration | P0 |
| TC-JOB-002 | Timeout/crash do worker | Status `failed`, log preservado, retomada possível | integration | P0 |
| TC-JOB-003 | Log com credenciais | Nunca expõe senha | unit | P0 |
| TC-JOB-004 | Migração Alembic em banco vazio | Cria schema; downgrade/upgrade ok | integration | P1 |

## 8. Bootloader e workspaces

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-BOT-001 | Geração do id do workspace (ano + INEP/entidade + RA) | Id estável e seguro para diretório | unit | P0 |
| TC-BOT-002 | Normalização de turma/disciplinas/alunos | Deduplica RA/disciplinas e ordena | unit | P0 |
| TC-BOT-003 | Salvar/listar/carregar/remover workspace | JSON atômico em `workspaces/<id>/workspace.json` | unit | P0 |
| TC-BOT-004 | Estação zerada | Mostra estado vazio e botão de conectar | e2e | P0 |
| TC-BOT-005 | Login manual no portal (janela visível) | Robô detecta login, seleciona perfil e continua | e2e real | P0 |
| TC-BOT-006 | Escola com 2 turmas | Coleta disciplinas de cada turma e alunos (RA + nome) | e2e real | P0 |
| TC-BOT-007 | Professor com 2 escolas | Cria 2 workspaces separados | e2e real | P0 |
| TC-BOT-008 | Janela fechada/timeout no login | Status `erro`, log claro, UI não trava | integração | P1 |

## 8.1 Pacote de Cadastros (prof_iseduc ↔ SysAva)

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-CAD-001 | Montar pacote de um workspace | Escola, professor, turmas, disciplinas e alunos no schema canônico | unit | P0 |
| TC-CAD-002 | Validar pacotes inválidos | Lista de erros clara (escola/turma/RA duplicado) | unit | P0 |
| TC-CAD-003 | Exportar/ler `.zip` com CSVs | `cadastros.json`, `manifest.json` e CSVs presentes; roundtrip | unit | P0 |
| TC-CAD-004 | Fundir pacote em workspace | Turmas mescladas por código; disciplinas/alunos unidos | unit | P0 |
| TC-CAD-005 | Importar no SysAva (dry-run) | Mostra novos/existentes sem gravar | unit/integração | P0 |
| TC-CAD-006 | Reimportar no SysAva | Idempotente: 0 novos, todas matrículas existentes | integração | P0 |
| TC-CAD-007 | Exportar cadastros atuais do SysAva | Gera `.zip` no mesmo schema | integração | P1 |
| TC-CAD-008 | Admin: upload/prévia/aplicar | Fluxo funciona e exibe log | e2e/manual | P1 |

## 8.2 Estação: Aulas, Notas e Backup

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-EST-001 | Salvar/carregar aulas coletadas | JSON por workspace preserva registros e metadata | unit | P0 |
| TC-EST-002 | Salvar/consultar notas por turma/disciplina/trimestre | Snapshot correto em `notas_portal.json` | unit | P0 |
| TC-EST-003 | Coletar registros de aulas no portal | Login manual, lê tabela e salva por workspace | e2e real | P0 |
| TC-EST-004 | Coletar notas no portal | Seleciona turma/disciplina/trimestre e lê NM/MT | e2e real | P0 |
| TC-EST-005 | Backup de final de ano | Gera zip com manifesto/workspace/dados e sem `.env` | unit | P0 |

## 8.3 Login multi-professor e workspaces

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-AUTH-001 | Criar primeiro usuário local | Vira admin; senha com PBKDF2/salt | unit | P0 |
| TC-AUTH-002 | Criar segundo professor | Login individual; lista oculta hash/salt | unit | P0 |
| TC-AUTH-003 | Autenticação correta/errada/usuário inexistente | Retorna usuário ou None | unit | P0 |
| TC-AUTH-004 | Professor vê apenas workspaces do seu RA/nome | Admin vê todos; professor vê os seus | unit/manual | P0 |
| TC-AUTH-005 | Trocar workspace ativo na barra lateral | Conteúdo de Aulas/Notas/Backup muda para o workspace | manual | P0 |
| TC-AUTH-006 | Coleta com login do portal de outro professor (RA diferente) | Bloqueada com aviso | integração | P0 |
| TC-AUTH-007 | Sair / trocar professor | Limpa sessão e volta ao login | manual | P1 |

## 8.4 Credenciais Windows e sessão persistente

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-CRED-001 | Salvar credenciais no Windows (keyring) | Credencial gravada/recuperada e removida; sem arquivo texto | unit/manual | P0 |
| TC-CRED-002 | Fallback DPAPI quando keyring indisponível | Arquivo cifrado por usuário Windows; leitura/remoção | integração | P1 |
| TC-CRED-003 | Sessão Playwright salva por professor | storage_state criado/reutilizado/removido | unit | P0 |
| TC-CRED-004 | Coleta com sessão válida | Não pede login; coleta normalmente | e2e real | P0 |
| TC-CRED-005 | Credenciais salvas inválidas/expiradas | Fallback para login manual na janela | integração | P1 |
| TC-CRED-006 | Limpar credenciais/sessão na Estação | Status volta a “não salvo” | manual | P1 |

## 8.5 Dashboard e planejamento

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-DASH-001 | Adicionar plano de aula | Plano salvo com status pendente e id único | unit | P0 |
| TC-DASH-002 | Plano duplicado (turma/disciplina/número) | Rejeitado com erro claro | unit | P0 |
| TC-DASH-003 | Alterar status e remover plano | Atualiza/remove no JSON do workspace | unit | P0 |
| TC-DASH-004 | Consolidação de aulas | Confirma contagem de confirmadas/aguardando/excluídas/prontas/pendentes/faltantes | unit | P0 |
| TC-DASH-005 | Aba Aulas/Notas com dados coletados | Exibe métricas, filtros e tabelas | manual | P1 |
| TC-DASH-006 | Aba Planejamento na UI | Formulário, filtros, status e remoção funcionam | manual | P1 |
| TC-DASH-007 | Aba Backup | Gera zip e permite download | manual | P1 |

## 8.6 Horário semanal

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-HOR-001 | Derivar horário de registros confirmados | Agrupa por turma/disciplina/dia/horário e conta ocorrências; ignora aguardando/excluídas | unit | P0 |
| TC-HOR-002 | Sugerir horário por turma/disciplina/dia | Retorna horários do horário semanal | unit | P0 |
| TC-HOR-003 | Salvar/carregar `horario_semanal.json` | Persistência por workspace | unit | P0 |
| TC-HOR-004 | Coleta de aulas atualiza horário | Horário semanal gerado ao final da coleta | integração | P1 |
| TC-HOR-005 | Planejamento com horário sugerido | Formulário mostra selectbox com sugestões e permite digitar outro | manual | P1 |

## 8.7 Configurações de carga horária/rótulos/grade

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-CFG-001 | Inferir tipo de carga por disciplina | Anuais (PCII/Mentorias/IA) = anual; demais = mensal | unit | P0 |
| TC-CFG-002 | Adicionar/editar/remover rótulo | Rótulo salvo com tipo anual/mensal | unit | P0 |
| TC-CFG-003 | Preencher rótulos selecionados com disciplina | Células com o rótulo recebem a disciplina | unit | P0 |
| TC-CFG-004 | Gerar horário semanal manual | `horario_semanal.json` com fonte=settings, manual=true, tipo_carga | unit | P0 |
| TC-CFG-005 | Coleta de aulas com grade manual | Não sobrescreve a grade manual | integração | P0 |
| TC-CFG-006 | Gerar planos da semana | Cria pendentes sem duplicar data/horário/disciplina | manual | P1 |

## 8.8 Calendário anual, horários e ementas (PDF SEDUC)

| ID | Cenário | Esperado | Tipo | Prioridade |
|---|---|---|---|---|
| TC-CAL-001 | Extrair calendário de texto/PDF | Início/fim, trimestres, feriados e sábados letivos preenchidos | unit | P0 |
| TC-EME-001 | Extrair seções da ementa | Resumo, objetivos, conteúdos, avaliação e trimestres | unit | P0 |
| TC-EME-002 | Segmentar PDF por disciplina | Identifica disciplina pelo nome do arquivo/títulos | unit | P0 |
| TC-EME-003 | Persistir e fundir calendário/ementas | JSON por workspace; merge preserva conteúdo existente | unit | P0 |
| TC-HOR-006 | Salvar horários/intervalos da escola | Sincroniza horários da grade semanal | unit | P0 |
| TC-EME-004 | Importar PDF real da SEDUC | Extrai dados úteis e permite revisão/edição | manual | P1 |
| TC-EME-005 | Ementa exibida no Planejamento | Expander com ementa da disciplina selecionada | manual | P1 |
| TC-FRE-001 | Configurar frequência | Toggle ativo/inativo e exclusão de alunos da lista persistem | unit | P0 |
| TC-FRE-002 | Plano com lista de faltas | Salva faltas (RA/nome), total e presentes; edição atualiza | unit | P0 |
| TC-TRI-001 | Planejamento trimestral com dados dos PDFs | Período/dias/limite, ementa/objetivos e planos do trimestre | unit | P0 |
| TC-TRI-002 | HTML imprimível A4 | Contém escola/professor/turma/ementa/planos/faltas e botão imprimir | unit | P0 |
| TC-TRI-003 | Impressão/entrega à coordenação | Baixar HTML e imprimir/salvar em PDF no navegador | manual | P1 |
| TC-IA-001 | Configurar token OpenAI/DeepSeek/Gemini | Token salvo no cofre (keyring/DPAPI), não aparece em texto puro | unit | P0 |
| TC-IA-002 | Chamadas OpenAI/Gemini | Endpoint, headers e payload corretos; sem token na URL do Gemini | unit | P0 |
| TC-IA-003 | Sem token de IA | Assistente responde navegação/agenda e orienta configurar token | unit | P0 |
| TC-AGE-001 | Agenda CRUD | Adiciona, lista próximos/texto, conclui/reabre, remove | unit | P0 |
| TC-AGE-002 | Comando natural de agenda | "agendar reunião dia 20/12 às 14h" cria compromisso correto | unit | P0 |
| TC-ASS-001 | Navegação local | Perguntas "onde/como" retornam a página/aba certa | unit | P0 |
| TC-ASS-002 | Gerar plano com IA + salvar | Plano gerado editável, baixável e salvo na fila com `detalhes` | manual | P1 |
| TC-REN-001 | Baixar fichas de rendimento | PDFs salvos em `fichas_rendimento` com meta; falhas registradas | e2e real | P1 |
| TC-REN-002 | Gerar rendimento_situacao | HTML/JSON gerados com turmas, disciplinas, RA e RPT | unit | P0 |
| TC-REN-003 | Página Rendimentos no assistente/página | Aba Notas & Rendimentos e comandos de chat acionam fluxos | manual | P1 |
| TC-REC-001 | Recuperação local + dry-run | Caderno RPT salva; payload monta coluna 1RPT/2RPT/3RPT | unit | P0 |
| TC-REC-002 | Lançar recuperação no portal | Aba RESULTADO DO TRIMESTRE, recalcular, reload, conferir/regravar | e2e real | P1 |
| TC-SYS-001 | Importar notas do SysAva | student_scores vira notas_locais (NM1–NM3 por trimestre) | unit | P0 |
| TC-SYS-002 | Importar frequência/aulas/grade | Frequência salva, aulas mescladas sem duplicar, grade/rótulos/horários aplicados | unit | P0 |
| TC-SYS-003 | Importar de .zip de backup | Localiza plugins/ e banco/backup_clean.db e importa em dry-run/aplicar | unit | P1 |
| TC-SYS-004 | Simulação (não grava) | Contagens exibidas sem alterar arquivos do workspace | unit | P0 |

## 9. Regressão e exceções

- Todo bug corrigido ganha um caso de regressão com ID próprio.
- Casos de exceção devem simular portal lento, seletor ausente, sessão expirada,
  arquivo ausente e payload corrompido.
