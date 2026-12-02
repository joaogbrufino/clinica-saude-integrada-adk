"""Definição dos agentes da Clínica Saúde Integrada (Google ADK).

Arquitetura (multiagente, coordenada por transferência):

    agente_triagem  (root_agent / orquestrador)
      tools: registrar_dados_paciente, listar_especialidades
      guardrail: before_model_callback -> emergência => pronto-socorro
      └── agente_agenda  (sub-agente)
            tools: consultar_especialistas, verificar_convenio, agendar_consulta,
                   cancelar_consulta, consultar_agendamentos_paciente

A triagem passa o controle para a agenda via ``transfer_to_agent`` (ferramenta
criada automaticamente pelo ADK quando há ``sub_agents``). Ambos compartilham a
mesma sessão, portanto o mesmo ``state`` (memória).
"""

import os

from google.adk.agents import Agent

from .guardrails import guardrail_emergencia
from .prompts import instrucao_agenda, instrucao_triagem
from .tools import (
    agendar_consulta,
    cancelar_consulta,
    consultar_agendamentos_paciente,
    consultar_especialistas,
    listar_especialidades,
    registrar_dados_paciente,
    verificar_convenio,
)

MODELO = os.getenv("CLINICA_MODEL", "gemini-2.5-flash")


def _modelo():
    """Gemini por padrão. Nomes no formato 'provedor/modelo' usam LiteLLM
    (ex.: 'anthropic/claude-sonnet-4-5', 'openai/gpt-4o'); requer `pip install litellm`."""
    if "/" in MODELO:
        from google.adk.models.lite_llm import LiteLlm
        return LiteLlm(model=MODELO)
    return MODELO


agente_agenda = Agent(
    name="agente_agenda",
    model=_modelo(),
    description=(
        "Gestão de agenda: consulta médicos e horários livres, verifica convênios aceitos, "
        "agenda, remarca e cancela consultas. Use quando o paciente quiser marcar, remarcar, "
        "cancelar ou ver horários."
    ),
    instruction=instrucao_agenda,
    tools=[
        consultar_especialistas,
        verificar_convenio,
        agendar_consulta,
        cancelar_consulta,
        consultar_agendamentos_paciente,
        listar_especialidades,
    ],
    before_model_callback=guardrail_emergencia,
)

root_agent = Agent(
    name="agente_triagem",
    model=_modelo(),
    description=(
        "Recepção e pré-triagem: acolhe o paciente, coleta nome, convênio e sintomas, "
        "sugere a especialidade e identifica emergências."
    ),
    instruction=instrucao_triagem,
    tools=[registrar_dados_paciente, listar_especialidades],
    sub_agents=[agente_agenda],
    before_model_callback=guardrail_emergencia,
)
