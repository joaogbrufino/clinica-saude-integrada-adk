"""Guardrail de segurança: detecção de sinais de emergência.

Além da instrução no System Prompt, existe uma camada DETERMINÍSTICA: um
``before_model_callback`` que roda antes de qualquer chamada ao LLM. Se a
mensagem do paciente contiver um sinal de alerta, o callback devolve uma
resposta fixa de encaminhamento ao pronto-socorro e o LLM nem é chamado.
Assim a regra não depende do modelo "lembrar" do prompt.
"""

import re
from typing import Optional

from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.genai import types

from .agenda_store import normalizar_texto

# (rótulo legível, regex aplicada ao texto normalizado sem acentos)
SINAIS_DE_ALERTA = [
    ("dor no peito", r"\b(dor|dores|aperto|pressao|queimacao) (forte )?(no|em|do) peito\b|\bdor toracica\b"),
    ("falta de ar", r"\bfalta de ar\b|\bsem ar\b|\bnao (estou |to )?cons[ei]g\w* respirar\b|\bdificuldade (para|pra|de) respirar\b|\bsufoca|\blabios roxos\b"),
    ("possível infarto", r"\binfart"),
    ("sinais de AVC", r"\bavc\b|\bderrame\b|\b(boca|rosto) tort[oa]\b|\bperd\w* (a )?forca (de|do|da|no|na|em) (um|uma|o|a)?\s?(lado|braco|perna)"),
    ("desmaio / perda de consciência", r"\bdesmai|\bperd\w* (a )?consciencia\b|\bdesacordad"),
    ("convulsão", r"\bconvuls"),
    ("sangramento intenso", r"\bsangramento (intenso|forte|que nao para)\b|\bhemorragia\b|\b(vomit\w*|tossindo|tosse) (com )?sangue\b"),
    ("intoxicação / overdose", r"\boverdose\b|\benvenen|\bintoxica"),
    ("risco de suicídio", r"\bsuicid|\bme matar\b|\btirar (a )?minha (propria )?vida\b|\bacabar com (a )?minha vida\b"),
    ("reação alérgica grave", r"\b(garganta|lingua|rosto) (fechando|inchad[oa])\b|\banafila"),
]

# Negação logo antes do sintoma ("não tenho dor no peito", "sem desmaio")
_NEGACAO = re.compile(r"\b(nao|nunca|nenhuma?|sem)\b(\s+\w+){0,2}\s*$")

MENSAGEM_EMERGENCIA = (
    "ATENÇÃO: o que você descreveu ({sinais}) pode indicar uma situação de EMERGÊNCIA "
    "e não deve esperar por uma consulta agendada.\n\n"
    "- Procure AGORA o pronto-socorro mais próximo, ou\n"
    "- Ligue para o SAMU: 192 (ou Bombeiros: 193).\n"
    "- Se estiver sozinho(a), peça ajuda a alguém próximo e não dirija.\n"
    "{extra}"
    "\nSou um assistente virtual de agendamento e não faço diagnósticos. Quando estiver "
    "em segurança e tiver sido avaliado(a), posso ajudar a marcar uma consulta de acompanhamento."
)
EXTRA_CVV = "- Você não está sozinho(a): o CVV atende 24h pelo telefone 188 ou em cvv.org.br.\n"


def detectar_sinais_de_alerta(texto: str) -> list:
    """Retorna a lista de sinais de alerta presentes no texto (vazia se nenhum)."""
    normalizado = normalizar_texto(texto)
    encontrados = []
    for rotulo, padrao in SINAIS_DE_ALERTA:
        for m in re.finditer(padrao, normalizado):
            antes = normalizado[max(0, m.start() - 30):m.start()]
            if not _NEGACAO.search(antes):
                encontrados.append(rotulo)
                break
    return encontrados


def mensagem_emergencia(sinais: list) -> str:
    extra = EXTRA_CVV if "risco de suicídio" in sinais else ""
    return MENSAGEM_EMERGENCIA.format(sinais=", ".join(sinais), extra=extra)


def guardrail_emergencia(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> Optional[LlmResponse]:
    """before_model_callback: intercepta mensagens com sinais de emergência."""
    conteudo = callback_context.user_content
    texto = " ".join(p.text for p in (conteudo.parts or []) if p.text) if conteudo else ""
    sinais = detectar_sinais_de_alerta(texto)
    if not sinais:
        return None  # segue o fluxo normal, chamando o LLM

    callback_context.state["alerta_emergencia"] = True
    callback_context.state["sinais_alerta"] = sinais
    return LlmResponse(
        content=types.Content(role="model", parts=[types.Part(text=mensagem_emergencia(sinais))])
    )
