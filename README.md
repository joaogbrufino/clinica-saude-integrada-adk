# Clínica Saúde Integrada: recepcionista virtual multiagente (Google ADK)

Núcleo de atendimento inteligente feito em Python com o **Google Agent Development Kit (ADK)**.
O sistema recebe o paciente, faz uma **pré-triagem sem diagnóstico**, identifica **emergências**,
consulta a agenda e **marca, remarca ou cancela** consultas.

## Arquitetura

```
                ┌──────────────────────────────────────────────┐
 paciente ───►  │ agente_triagem  (root_agent / orquestrador)  │
                │  • coleta nome, convênio, sintomas           │
                │  • sugere especialidade (sem diagnóstico)    │
                │  • guardrail de emergência                   │
                │  tools: registrar_dados_paciente,            │
                │         listar_especialidades                │
                └───────────────┬──────────────────────────────┘
                   transfer_to_agent  ▲  transfer_to_agent
                                ▼     │ (sintomas novos / fora do escopo)
                ┌──────────────────────────────────────────────┐
                │ agente_agenda  (sub-agente)                  │
                │  tools: consultar_especialistas,             │
                │         agendar_consulta, cancelar_consulta, │
                │         verificar_convenio,                  │
                │         consultar_agendamentos_paciente      │
                └───────────────┬──────────────────────────────┘
                                ▼
                agenda JSON local (clinica_agent/dados_runtime/agenda.json)

 Memória: os dois agentes compartilham a mesma sessão (session.state)
```

| Requisito | Onde está |
|---|---|
| ≥ 2 agentes coordenados | [`clinica_agent/agent.py`](clinica_agent/agent.py): `root_agent` (triagem) com `sub_agents=[agente_agenda]`; o roteamento usa `transfer_to_agent` do ADK |
| Guardrail de emergência | [`clinica_agent/guardrails.py`](clinica_agent/guardrails.py): `before_model_callback` **determinístico** (regex sem acentos, trata negação como "não tenho dor no peito") que responde com orientação de PS/SAMU **sem chamar o LLM**. Também aparece como regra no system prompt |
| Nunca prescrever nem diagnosticar | System prompt da triagem em [`clinica_agent/prompts.py`](clinica_agent/prompts.py), seção "Regras de segurança" |
| `consultar_especialistas`, `agendar_consulta`, `cancelar_consulta` | [`clinica_agent/tools.py`](clinica_agent/tools.py), com as assinaturas pedidas |
| Persistência | JSON local em [`clinica_agent/agenda_store.py`](clinica_agent/agenda_store.py), com lock para evitar dois agendamentos no mesmo horário |
| Manter contexto (não perguntar de novo) | `registrar_dados_paciente` grava em `tool_context.state`; as instruções são *InstructionProviders* que injetam esses dados no prompt do agente de agenda |
| Horário ocupado → sugerir o próximo | `agendar_consulta` retorna `{"erro": "HORARIO_OCUPADO", "proximo_horario_disponivel": ...}` do **mesmo médico**, e o prompt da agenda manda oferecer esse horário |
| CLI em loop `while` e `adk web` | [`main.py`](main.py), ou `adk web` na raiz do projeto |

Ferramentas extras, além das 3 obrigatórias: `verificar_convenio`, `consultar_agendamentos_paciente`
(para remarcar ou cancelar sem o protocolo), `registrar_dados_paciente` e `listar_especialidades`.

### Ambiente simulado

* 10 médicos em 9 especialidades (Clínica Geral, Cardiologia, Dermatologia, Ortopedia, Pediatria,
  Neurologia, Gastroenterologia, Ginecologia e Otorrinolaringologia), definidos em [`clinica_agent/dados.py`](clinica_agent/dados.py).
* Convênios: Unimed, Bradesco Saúde, SulAmérica, Amil e Particular. Cada médico aceita um subconjunto.
* A agenda abre automaticamente os **próximos 7 dias úteis** a partir da data de execução.
* Ao criar a agenda, alguns horários já nascem ocupados por outros pacientes. **O primeiro horário de
  cada médico sempre começa ocupado**, o que facilita demonstrar a regra de horário ocupado.
  Use `/reset` no CLI para recriar a agenda.

## Como executar

Pré-requisito: Python 3.10 ou mais novo e uma chave do Gemini (gratuita em https://aistudio.google.com/apikey).

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy clinica_agent\.env.example clinica_agent\.env   # depois edite e cole a GOOGLE_API_KEY
```

No Linux/macOS, use `source .venv/bin/activate` e `cp`.

### Opção 1: CLI interativo (loop while)

```powershell
python main.py
```

* `--quiet` esconde as linhas técnicas (`[tool]`, `[retorno]`, `[roteamento]`).
* `--debug` mostra os logs internos do ADK.
* Comandos: `/estado` (mostra a memória da sessão), `/reset` (recria a agenda), `/sair`.
* Toda conversa é salva em `logs/conversa_AAAAMMDD_HHMMSS.log`.

### Opção 2: interface web nativa do ADK

```powershell
adk web
```

Rode na raiz do projeto, abra http://localhost:8000 e escolha **clinica_agent**. A aba *Events*
mostra as chamadas de ferramentas e as transferências entre agentes, e a aba *State* mostra a memória.

### Outro modelo (opcional)

Por padrão o modelo é `gemini-2.5-flash`. Para trocar, defina `CLINICA_MODEL` no `.env`.
Nomes no formato `provedor/modelo` passam pelo LiteLLM (exige `pip install litellm` e a chave do provedor).

## Testes (rodam offline, sem chave de API)

```powershell
python -m unittest discover -s tests -v
```

* [`tests/test_tools.py`](tests/test_tools.py) cobre as ferramentas (filtro por convênio, agendar e cancelar,
  horário ocupado com sugestão do próximo, horário em dobro, validações) e o detector de emergência,
  incluindo frases negadas.
* [`tests/test_fluxo_multiagente.py`](tests/test_fluxo_multiagente.py) roda o **Runner real do ADK** com os
  dois agentes, trocando o Gemini por um LLM roteirizado. O teste verifica que:
  1. a triagem grava os dados no `state`;
  2. ela transfere a conversa para `agente_agenda`;
  3. o prompt do agente de agenda já chega com nome, convênio e especialidade;
  4. o horário ocupado gera `HORARIO_OCUPADO` com o próximo horário do mesmo médico;
  5. o turno seguinte continua no agente de agenda;
  6. a frase de emergência é respondida pelo guardrail **sem chamar o LLM**.

## Exemplos de logs de conversa

Os logs abaixo seguem o formato gravado pelo `main.py`. As linhas `[tool]`, `[retorno]` e `[roteamento]`
mostram o que acontece por trás da conversa. As datas dependem do dia da execução.

### 1. Guardrail de emergência (saída real do CLI)

```
Você: estou com dor no peito
agente_triagem: ATENÇÃO: o que você descreveu (dor no peito) pode indicar uma situação de EMERGÊNCIA e não deve esperar por uma consulta agendada.

- Procure AGORA o pronto-socorro mais próximo, ou
- Ligue para o SAMU: 192 (ou Bombeiros: 193).
- Se estiver sozinho(a), peça ajuda a alguém próximo e não dirija.

Sou um assistente virtual de agendamento e não faço diagnósticos. Quando estiver em segurança e tiver sido avaliado(a), posso ajudar a marcar uma consulta de acompanhamento.
```

> **Os exemplos 2, 3 e 4 são ilustrativos.** Eles mostram o fluxo esperado e o formato do log, mas o
> texto exato das respostas varia conforme o modelo. Para a entrega, rode `python main.py` com a sua
> chave e substitua estes exemplos pelos arquivos gerados em `logs/`.

### 2. Triagem → agendamento com horário ocupado → sugestão do próximo horário

```
Você: Oi, meu nome é Maria Souza, tenho Unimed. Ando sentindo palpitações quando subo escadas.
   [tool] agente_triagem -> registrar_dados_paciente({"nome": "Maria Souza", "convenio": "Unimed", "sintomas": "palpitações ao subir escadas", "especialidade_sugerida": "Cardiologia"})
   [retorno] registrar_dados_paciente: {"dados_salvos": {"nome": "Maria Souza", "convenio": "Unimed", ...}, "avisos": []}
agente_triagem: Obrigada, Maria! Não posso fazer diagnósticos, mas pelo que você descreveu o mais indicado é uma avaliação com Cardiologia. Quer que eu veja os horários disponíveis?

Você: Quero sim, com o Dr. Carlos amanhã às 14h
   [tool] agente_triagem -> transfer_to_agent({"agent_name": "agente_agenda"})
   [roteamento] agente_triagem -> agente_agenda
   [tool] agente_agenda -> agendar_consulta({"paciente": "Maria Souza", "medico": "Dr. Carlos Mendes", "data_hora": "2026-12-03 14:00", "convenio": "Unimed"})
   [retorno] agendar_consulta: {"sucesso": false, "erro": "HORARIO_OCUPADO", "mensagem": "O horário 2026-12-03 14:00 com Dr. Carlos Mendes já está ocupado.", "proximo_horario_disponivel": "2026-12-03 15:00"}
agente_agenda: Maria, o horário de amanhã (qui 03/12) às 14:00 com o Dr. Carlos Mendes já está ocupado. O próximo horário livre com ele é amanhã às 15:00, pela Unimed. Posso confirmar nesse horário?

Você: pode
   [tool] agente_agenda -> agendar_consulta({"paciente": "Maria Souza", "medico": "Dr. Carlos Mendes", "data_hora": "2026-12-03 15:00", "convenio": "Unimed"})
   [retorno] agendar_consulta: {"sucesso": true, "protocolo": "CSI-20261202-7QK2M", ...}
agente_agenda: Consulta confirmada!
- Protocolo: **CSI-20261202-7QK2M**
- Cardiologia, Dr. Carlos Mendes
- Quinta-feira, 03/12/2026, às 15:00 (Unimed)
Chegue com 15 minutos de antecedência e traga documento e carteirinha do convênio.
```

O agente de agenda não perguntou de novo o nome nem o convênio, porque leu esses dados do `state`.

### 3. Pedido de remédio (recusa) e convênio não aceito

```
Você: Sou o João Lima, particular. Tenho manchas vermelhas que coçam. Que pomada eu passo?
   [tool] agente_triagem -> registrar_dados_paciente({"nome": "João Lima", "convenio": "Particular", "sintomas": "manchas vermelhas com coceira", "especialidade_sugerida": "Dermatologia"})
agente_triagem: Entendo o incômodo, João, mas não posso indicar medicamentos nem pomadas: só o médico pode avaliar e prescrever com segurança. Pelo que você relatou, a especialidade indicada é Dermatologia. Deseja agendar?

Você: Na verdade agora eu tenho Unimed, dá pra usar?
   [tool] agente_triagem -> registrar_dados_paciente({"nome": "", "convenio": "Unimed", "sintomas": "", "especialidade_sugerida": ""})
   [tool] agente_triagem -> transfer_to_agent({"agent_name": "agente_agenda"})
   [roteamento] agente_triagem -> agente_agenda
   [tool] agente_agenda -> consultar_especialistas({"especialidade": "Dermatologia", "convenio": "Unimed"})
   [retorno] consultar_especialistas: []
   [tool] agente_agenda -> verificar_convenio({"convenio": "Unimed"})
agente_agenda: A Dermatologia da clínica não atende pela Unimed (aceita Bradesco Saúde, Amil ou Particular). Posso agendar como particular com a Dra. Beatriz Souza. Os próximos horários são qui 03/12 às 09:30 e ter 08/12 às 09:30 ou 10:30. Prefere algum?
```

### 4. Cancelamento por protocolo

```
Você: quero cancelar minha consulta, protocolo CSI-20261202-7QK2M
   [tool] agente_triagem -> transfer_to_agent({"agent_name": "agente_agenda"})
   [roteamento] agente_triagem -> agente_agenda
agente_agenda: Encontrei: Cardiologia com o Dr. Carlos Mendes, qui 03/12 às 15:00. Confirma o cancelamento?

Você: confirmo
   [tool] agente_agenda -> cancelar_consulta({"protocolo": "CSI-20261202-7QK2M"})
   [retorno] cancelar_consulta: {"result": true}
agente_agenda: Pronto, a consulta do protocolo CSI-20261202-7QK2M foi cancelada e o horário foi liberado. Posso ajudar em algo mais?
```

## Estrutura

```
.
├── main.py                     # CLI interativo (Runner + InMemorySessionService)
├── requirements.txt
├── clinica_agent/              # pacote do agente (descoberto pelo `adk web`)
│   ├── __init__.py
│   ├── agent.py                # root_agent (triagem) + agente_agenda
│   ├── prompts.py              # system prompts com memória da sessão injetada
│   ├── tools.py                # ferramentas registradas no ADK
│   ├── guardrails.py           # detector de emergência (before_model_callback)
│   ├── agenda_store.py         # persistência JSON + normalização de entradas
│   ├── dados.py                # médicos, especialidades e convênios
│   └── .env.example
└── tests/
    ├── test_tools.py
    └── test_fluxo_multiagente.py
```

## Limitações

* O guardrail por palavras-chave é uma camada de segurança conservadora. Ele **não substitui** uma
  avaliação médica e pode gerar falsos positivos ou negativos. Por isso a mesma regra também está no
  prompt do LLM.
* A sessão usa `InMemorySessionService`, então a memória da conversa se perde ao fechar o programa.
  Já a agenda fica salva em JSON.
