<div align="center">

<img src="https://www.unirv.edu.br/icones2023/logo_24.png" alt="Logo da UniRV - Universidade de Rio Verde" width="260">

# Clínica Saúde Integrada

**Recepcionista virtual multiagente: pré-triagem, guardrail de emergência e agendamento de consultas**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Google ADK](https://img.shields.io/badge/Google%20ADK-2.15-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://google.github.io/adk-docs/)
[![Gemini](https://img.shields.io/badge/Gemini-3.5%20Flash%20Lite-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)](https://ai.google.dev/)
<br>
[![Testes](https://img.shields.io/badge/testes-10%20passando-2EA44F?style=for-the-badge&logo=checkmarx&logoColor=white)](#testes)
[![Agentes](https://img.shields.io/badge/agentes-2-F59E0B?style=for-the-badge)](#arquitetura)
[![UniRV](https://img.shields.io/badge/UniRV-atividade%20acad%C3%AAmica-00796B?style=for-the-badge)](https://www.unirv.edu.br/)

[Início rápido](#início-rápido) · [Tour pela interface](#tour-pela-interface) · [Arquitetura](#arquitetura) · [Ferramentas](#ferramentas) · [Exemplos de conversa](#exemplos-de-conversa) · [Testes](#testes)

<br>

<img src="docs/images/04-confirmacao.png" alt="Interface web do ADK mostrando o agente de agenda confirmando uma consulta de Ortopedia com protocolo, depois de recusar um horário ocupado" width="900">

<sub>Consulta confirmada pela interface web do ADK (<code>adk web</code>). Veja a jornada completa no <a href="#tour-pela-interface">tour pela interface</a>.</sub>

</div>

---

## Sobre o projeto

Núcleo de atendimento inteligente da **Clínica Saúde Integrada**, feito em Python com o
**Google Agent Development Kit (ADK)**. O sistema atua como recepcionista virtual: entende o que o
paciente precisa, faz uma pré-triagem **sem diagnosticar**, identifica emergências, consulta a agenda
e marca, remarca ou cancela consultas.

| | Destaque | Como funciona |
|:-:|---|---|
| 🧭 | **Dois agentes coordenados** | A triagem recebe o paciente e passa a conversa para o agente de agenda quando ele quer marcar, remarcar ou cancelar |
| 🚨 | **Guardrail de emergência** | Sinais como dor no peito ou falta de ar geram orientação de pronto-socorro e SAMU (192) **antes** de chamar o modelo |
| 🧠 | **Memória da conversa** | Nome, convênio e sintomas informados na triagem não são perguntados de novo no agendamento |
| 📅 | **Agenda com validação** | Horário ocupado gera erro tratado e o agente já sugere o próximo horário livre do mesmo médico |
| 💊 | **Sem receitas nem diagnósticos** | A triagem só sugere a especialidade adequada aos sintomas |

## Sumário

- [Início rápido](#início-rápido)
- [Tour pela interface](#tour-pela-interface)
- [Arquitetura](#arquitetura)
- [Ferramentas](#ferramentas)
- [Requisitos da atividade](#requisitos-da-atividade)
- [Como executar](#como-executar)
- [Testes](#testes)
- [Exemplos de conversa](#exemplos-de-conversa)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Limitações](#limitações)

---

## Início rápido

> [!IMPORTANT]
> É preciso ter **Python 3.10 ou mais novo** e uma **chave do Gemini**, que é gratuita em
> [aistudio.google.com/apikey](https://aistudio.google.com/apikey).

**1. Clone o repositório e instale as dependências**

```powershell
git clone https://github.com/joaogbrufino/clinica-saude-integrada-adk.git
cd clinica-saude-integrada-adk
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**2. Configure a chave**

```powershell
copy clinica_agent\.env.example clinica_agent\.env
```

Abra `clinica_agent\.env` e cole a sua chave em `GOOGLE_API_KEY`.

**3. Converse com a recepcionista**

```powershell
python main.py
```

> [!TIP]
> No Linux ou macOS, ative o ambiente com `source .venv/bin/activate` e use `cp` no lugar de `copy`.

---

## Tour pela interface

Prefere ver antes de rodar? Esta é a jornada de um paciente fictício na interface web do ADK
(`adk web`), do primeiro contato até a consulta confirmada. Cada tela traz o que observar.

> [!TIP]
> Na interface, cada linha numerada (`#1`, `#2`...) é um evento. Os chips com ⚡ são chamadas de
> ferramenta, os com ✓ são as respostas delas, e a cor do ícone indica o agente: **roxo** é a triagem
> e **verde** é a agenda.

### 1. Triagem: o paciente descreve o que sente

<img src="docs/images/01-triagem.png" alt="Agente de triagem registra nome, convênio e sintomas de dor no joelho e sugere Ortopedia" width="100%">

**O que observar:** a triagem chama `registrar_dados_paciente` e responde com a especialidade
sugerida (**Ortopedia**), sem dar diagnóstico.

### 2. Memória: os dados ficam na sessão

<img src="docs/images/02-memoria-sessao.png" alt="Aba State do ADK mostrando nome, convênio, sintomas e especialidade sugerida gravados na sessão" width="100%">

**O que observar:** a aba **State** mostra `paciente_nome`, `paciente_convenio`, `paciente_sintomas` e
`especialidade_sugerida`. É essa memória que evita perguntar tudo de novo no agendamento.

### 3. Agendamento: horário ocupado com alternativa

<img src="docs/images/03-horario-ocupado.png" alt="Triagem transfere para o agente de agenda, que lista horários e, ao receber um horário ocupado, sugere o próximo livre" width="100%">

**O que observar:**
- o evento `agente_triagem → agente_agenda` marca a troca de agente;
- a agenda já sabe o nome e o convênio, porque leu esses dados da memória da sessão;
- o paciente pede um horário ocupado, `agendar_consulta` devolve o erro tratado e o agente já oferece
  o próximo horário livre do mesmo médico.

### 4. Confirmação com protocolo

<img src="docs/images/04-confirmacao.png" alt="Agente de agenda confirma a consulta e mostra protocolo, paciente, médico, data, hora e convênio" width="100%">

**O que observar:** a resposta final reúne protocolo, médico, data e convênio, e o protocolo vai para
o `state` (`ultimo_protocolo`) para facilitar um cancelamento depois.

### E se for uma emergência?

<img src="docs/images/05-emergencia.png" alt="Guardrail responde a dor no peito e falta de ar com orientação de pronto-socorro e SAMU 192" width="100%">

**O que observar:** não há nenhuma chamada de ferramenta nem do modelo entre a mensagem e a resposta.
O guardrail detecta os sinais de alerta e orienta procurar o pronto-socorro ou ligar para o SAMU (192)
na hora, registrando `alerta_emergencia` no `state`.

---

## Arquitetura

```mermaid
flowchart TD
    P([Paciente]) --> G{{"Guardrail de emergência<br/>(before_model_callback)"}}
    G -- "sinal de alerta" --> E["Orientação imediata:<br/>pronto-socorro / SAMU 192"]
    G -- "mensagem normal" --> T

    subgraph S["Sessão compartilhada (session.state = memória)"]
        T["<b>agente_triagem</b><br/>orquestrador<br/>coleta dados e sugere especialidade"]
        A["<b>agente_agenda</b><br/>consulta, agenda, remarca e cancela"]
        T -- "transfer_to_agent" --> A
        A -- "sintomas novos ou fora do escopo" --> T
    end

    A --> D[("Agenda em JSON<br/>dados_runtime/agenda.json")]
```

| Agente | Papel | Ferramentas |
|---|---|---|
| `agente_triagem` | Recebe o paciente, coleta nome, convênio e sintomas, sugere a especialidade e identifica emergências | `registrar_dados_paciente`, `listar_especialidades` |
| `agente_agenda` | Consulta horários, verifica convênios, agenda, remarca e cancela consultas | `consultar_especialistas`, `agendar_consulta`, `cancelar_consulta`, `verificar_convenio`, `consultar_agendamentos_paciente`, `listar_especialidades` |

Os dois agentes compartilham a mesma sessão. O que a triagem grava no `state` é injetado no prompt do
agente de agenda, por isso ele não pergunta de novo o nome nem o convênio.

<details>
<summary><b>Como o ADK desenha essa estrutura</b> (grafo da interface web)</summary>
<br>

<img src="docs/images/06-grafo-agentes.png" alt="Grafo do ADK: agente_triagem ligado ao agente_agenda e às suas ferramentas, e agente_agenda ligado a seis ferramentas" width="100%">

Na `adk web`, o grafo fica na aba **Info**. O botão de tela cheia amplia a visualização.

</details>

### Ambiente simulado

<details>
<summary><b>Médicos, convênios e agenda</b></summary>
<br>

- **10 médicos em 9 especialidades:** Clínica Geral, Cardiologia, Dermatologia, Ortopedia, Pediatria,
  Neurologia, Gastroenterologia, Ginecologia e Otorrinolaringologia
  (veja [`clinica_agent/dados.py`](clinica_agent/dados.py)).
- **Convênios:** Unimed, Bradesco Saúde, SulAmérica, Amil e Particular. Cada médico aceita uma parte deles.
- **Agenda:** abre automaticamente os próximos **7 dias úteis** a partir da data de execução.
- **Horários já ocupados:** a agenda nasce com alguns horários ocupados por outros pacientes. O
  **primeiro horário de cada médico sempre começa ocupado**, o que facilita demonstrar a regra de
  horário indisponível. Use `/reset` no CLI para recriar a agenda.

</details>

---

## Ferramentas

| Ferramenta | Usada por | O que faz |
|---|---|---|
| `consultar_especialistas(especialidade, convenio) -> list` | Agenda | Lista os médicos da especialidade que atendem pelo convênio (ou particular), com os horários livres |
| `agendar_consulta(paciente, medico, data_hora, convenio) -> dict` | Agenda | Valida o horário, registra a consulta e devolve o protocolo. Se o horário estiver ocupado, devolve `HORARIO_OCUPADO` com o próximo horário livre do mesmo médico |
| `cancelar_consulta(protocolo) -> bool` | Agenda | Cancela pelo protocolo e libera o horário |
| `verificar_convenio(convenio)` | Agenda | Diz se o convênio é aceito e em quais especialidades |
| `consultar_agendamentos_paciente(paciente)` | Agenda | Lista as consultas ativas do paciente, útil para remarcar ou cancelar sem o protocolo |
| `registrar_dados_paciente(...)` | Triagem | Grava nome, convênio, sintomas e especialidade na memória da sessão |
| `listar_especialidades()` | Ambos | Lista as especialidades atendidas e os convênios de cada uma |

As três primeiras são as obrigatórias da atividade e seguem as assinaturas do enunciado.

---

## Requisitos da atividade

| Requisito | Status | Onde está |
|---|:-:|---|
| Pelo menos 2 agentes especializados e coordenados | ✅ | [`agent.py`](clinica_agent/agent.py): `root_agent` com `sub_agents=[agente_agenda]` |
| Guardrail de emergência para pronto-socorro | ✅ | [`guardrails.py`](clinica_agent/guardrails.py) e prompt da triagem |
| Nunca prescrever medicamentos nem fechar diagnósticos | ✅ | Seção "Regras de segurança" em [`prompts.py`](clinica_agent/prompts.py) |
| Pelo menos 3 ferramentas registradas no ADK | ✅ | [`tools.py`](clinica_agent/tools.py) (7 ferramentas) |
| Persistência da agenda | ✅ | JSON local em [`agenda_store.py`](clinica_agent/agenda_store.py) |
| Manter o contexto entre os agentes | ✅ | `session.state` injetado nos prompts |
| Horário ocupado com sugestão do próximo horário | ✅ | `agendar_consulta` e prompt do agente de agenda |
| CLI em loop `while` ou `adk web` | ✅ | [`main.py`](main.py) e `adk web` |

---

## Como executar

### Opção 1: terminal (CLI)

```powershell
python main.py
```

| Opção ou comando | Efeito |
|---|---|
| `--quiet` | Esconde as linhas técnicas (`[tool]`, `[retorno]`, `[roteamento]`) |
| `--debug` | Mostra os logs internos do ADK |
| `/estado` | Mostra a memória da sessão |
| `/reset` | Recria a agenda e apaga as consultas marcadas |
| `/sair` | Encerra a conversa |

Toda conversa é salva em `logs/conversa_AAAAMMDD_HHMMSS.log`.

### Opção 2: interface web do ADK

```powershell
adk web
```

Rode na raiz do projeto, com o ambiente virtual ativado. Depois abra http://localhost:8000 e escolha
**clinica_agent**. A aba *Events* mostra as chamadas de ferramentas e as trocas de agente, e a aba
*State* mostra a memória da sessão. O [tour pela interface](#tour-pela-interface) mostra cada tela.

<details>
<summary><b>Usar outro modelo (opcional)</b></summary>
<br>

O modelo padrão é `gemini-3.5-flash-lite`. Para trocar, defina `CLINICA_MODEL` no `.env`. Nomes no formato
`provedor/modelo` (por exemplo `openai/gpt-4o-mini`) passam pelo LiteLLM, que exige
`pip install litellm` e a chave do provedor.

</details>

---

## Testes

Os testes rodam **offline**, sem chave de API.

```powershell
python -m unittest discover -s tests -v
```

| Arquivo | O que verifica |
|---|---|
| [`test_tools.py`](tests/test_tools.py) | Filtro por convênio, agendar e cancelar, horário ocupado com sugestão do próximo, bloqueio de horário duplicado, validações de entrada e detector de emergência (incluindo frases negadas) |
| [`test_fluxo_multiagente.py`](tests/test_fluxo_multiagente.py) | Roda o Runner real do ADK com os dois agentes, trocando o Gemini por um modelo com respostas pré-definidas: transferência entre agentes, memória no prompt da agenda, continuidade no agente de agenda e guardrail sem chamar o modelo |

---

## Exemplos de conversa

As linhas `[tool]`, `[retorno]` e `[roteamento]` mostram o que acontece por trás da conversa. As datas
dependem do dia da execução.

<details open>
<summary><b>1. Guardrail de emergência</b> (saída real do CLI)</summary>

```
Você: estou com dor no peito
agente_triagem: ATENÇÃO: o que você descreveu (dor no peito) pode indicar uma situação de EMERGÊNCIA e não deve esperar por uma consulta agendada.

- Procure AGORA o pronto-socorro mais próximo, ou
- Ligue para o SAMU: 192 (ou Bombeiros: 193).
- Se estiver sozinho(a), peça ajuda a alguém próximo e não dirija.

Sou um assistente virtual de agendamento e não faço diagnósticos. Quando estiver em segurança e tiver sido avaliado(a), posso ajudar a marcar uma consulta de acompanhamento.
```

</details>

> [!NOTE]
> **Os exemplos 2, 3 e 4 são ilustrativos.** Eles mostram o fluxo esperado e o formato do log, mas o
> texto exato das respostas varia conforme o modelo. Os logs reais de cada execução ficam em `logs/`.

<details>
<summary><b>2. Triagem, horário ocupado e sugestão do próximo horário</b></summary>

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

O agente de agenda não perguntou de novo o nome nem o convênio, porque leu esses dados da memória da sessão.

</details>

<details>
<summary><b>3. Pedido de remédio recusado e convênio não aceito</b></summary>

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

</details>

<details>
<summary><b>4. Cancelamento por protocolo</b></summary>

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

</details>

---

## Estrutura do projeto

```
.
├── main.py                     # CLI interativo (Runner + InMemorySessionService)
├── requirements.txt
├── clinica_agent/              # pacote do agente (descoberto pelo `adk web`)
│   ├── __init__.py
│   ├── agent.py                # root_agent (triagem) + agente_agenda
│   ├── prompts.py              # system prompts com a memória da sessão
│   ├── tools.py                # ferramentas registradas no ADK
│   ├── guardrails.py           # detector de emergência (before_model_callback)
│   ├── agenda_store.py         # persistência em JSON e normalização de entradas
│   ├── dados.py                # médicos, especialidades e convênios
│   └── .env.example
├── docs/images/                # prints da interface web do ADK usados neste README
└── tests/
    ├── test_tools.py
    └── test_fluxo_multiagente.py
```

## Limitações

> [!WARNING]
> Este é um projeto acadêmico com dados fictícios. Ele **não substitui** atendimento médico.

- O guardrail por palavras-chave é uma camada de segurança conservadora e pode gerar falsos positivos
  ou negativos. Por isso a mesma regra também está no prompt do modelo.
- A memória da conversa usa `InMemorySessionService` e se perde ao fechar o programa. A agenda fica
  salva em JSON.

---

<div align="center">

Atividade acadêmica · **UniRV - Universidade de Rio Verde**

[Voltar ao topo](#clínica-saúde-integrada)

</div>
