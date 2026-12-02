"""Ferramentas (tools) expostas aos agentes via ADK.

Cada função abaixo vira uma ``FunctionTool`` quando passada na lista ``tools``
de um ``Agent``. A docstring e os type hints viram a descrição/esquema que o
LLM enxerga. O parâmetro ``tool_context`` é injetado pelo ADK (não aparece para
o modelo) e dá acesso ao estado da sessão (memória da conversa).
"""

from datetime import datetime
from typing import Optional

from google.adk.tools import ToolContext

from . import agenda_store as store
from .dados import CONVENIOS, ESPECIALIDADES, MEDICOS


# --------------------------------------------------------------------------- #
# Ferramentas do Agente de Triagem
# --------------------------------------------------------------------------- #
def registrar_dados_paciente(
    nome: str,
    convenio: str,
    sintomas: str,
    especialidade_sugerida: str,
    tool_context: ToolContext,
) -> dict:
    """Salva na memória da sessão os dados do paciente coletados na triagem.

    Chame sempre que o paciente informar (ou corrigir) nome, convênio, sintomas
    ou quando você sugerir uma especialidade. Passe "" (texto vazio) nos campos
    que ainda não foram informados — eles NÃO apagam valores já salvos.

    Args:
        nome: Nome completo do paciente.
        convenio: Convênio informado (ex.: "Unimed") ou "Particular".
        sintomas: Resumo curto dos sintomas relatados pelo paciente.
        especialidade_sugerida: Especialidade médica sugerida/desejada (ex.: "Cardiologia").

    Returns:
        Os dados do paciente atualmente salvos na sessão e eventuais avisos.
    """
    avisos = []
    state = tool_context.state
    if nome.strip():
        state["paciente_nome"] = nome.strip()
    if convenio.strip():
        oficial = store.normalizar_convenio(convenio)
        if oficial:
            state["paciente_convenio"] = oficial
        else:
            avisos.append(
                f"Convênio '{convenio}' não é aceito pela clínica. Aceitos: "
                f"{', '.join(CONVENIOS)}. Pergunte se deseja atendimento particular."
            )
    if sintomas.strip():
        state["paciente_sintomas"] = sintomas.strip()
    if especialidade_sugerida.strip():
        oficial = store.normalizar_especialidade(especialidade_sugerida)
        if oficial:
            state["especialidade_sugerida"] = oficial
        else:
            avisos.append(
                f"Especialidade '{especialidade_sugerida}' não é atendida. "
                f"Disponíveis: {', '.join(ESPECIALIDADES)}."
            )
    return {
        "dados_salvos": {
            "nome": state.get("paciente_nome"),
            "convenio": state.get("paciente_convenio"),
            "sintomas": state.get("paciente_sintomas"),
            "especialidade_sugerida": state.get("especialidade_sugerida"),
        },
        "avisos": avisos,
    }


def listar_especialidades() -> list:
    """Lista as especialidades médicas atendidas pela clínica.

    Returns:
        Lista com o nome de cada especialidade e os convênios aceitos nela.
    """
    resultado = []
    for esp in ESPECIALIDADES:
        convenios = sorted({c for m in MEDICOS if m["especialidade"] == esp for c in m["convenios"]})
        resultado.append({"especialidade": esp, "convenios_aceitos": convenios})
    return resultado


# --------------------------------------------------------------------------- #
# Ferramentas do Agente de Gestão de Agenda
# --------------------------------------------------------------------------- #
def consultar_especialistas(especialidade: str, convenio: str) -> list:
    """Retorna os médicos da especialidade que atendem pelo convênio, com horários livres.

    Args:
        especialidade: Especialidade desejada (ex.: "Cardiologia", "dermatologista").
        convenio: Convênio do paciente (ex.: "Unimed") ou "Particular".

    Returns:
        Lista de médicos (nome, CRM, convênios aceitos e próximos horários livres no
        formato "AAAA-MM-DD HH:MM"). Lista vazia = nenhum médico daquela especialidade
        atende esse convênio (ou especialidade/convênio inexistente) — nesse caso use
        verificar_convenio para orientar o paciente.
    """
    esp = store.normalizar_especialidade(especialidade)
    conv = store.normalizar_convenio(convenio)
    if not esp or not conv:
        return []
    dados = store.carregar()
    resultado = []
    for medico in MEDICOS:
        if medico["especialidade"] != esp or conv not in medico["convenios"]:
            continue
        livres = store.horarios_livres(dados, medico["nome"])
        resultado.append({
            "medico": medico["nome"],
            "crm": medico["crm"],
            "especialidade": esp,
            "atende_pelo_convenio": conv,
            "convenios_aceitos": medico["convenios"],
            "horarios_livres": livres[:8],
            "total_horarios_livres": len(livres),
        })
    return resultado


def verificar_convenio(convenio: str) -> dict:
    """Verifica se a clínica aceita um convênio e em quais especialidades/médicos.

    Args:
        convenio: Nome do convênio a verificar (ex.: "Amil", "Hapvida").

    Returns:
        Dicionário indicando se o convênio é aceito e onde.
    """
    conv = store.normalizar_convenio(convenio)
    if not conv:
        return {
            "convenio_informado": convenio,
            "aceito": False,
            "convenios_aceitos_pela_clinica": list(CONVENIOS),
            "observacao": "Todas as especialidades atendem como Particular.",
        }
    por_especialidade = {}
    for m in MEDICOS:
        if conv in m["convenios"]:
            por_especialidade.setdefault(m["especialidade"], []).append(m["nome"])
    return {
        "convenio_informado": convenio,
        "convenio": conv,
        "aceito": True,
        "especialidades_e_medicos": por_especialidade,
        "especialidades_nao_cobertas": [e for e in ESPECIALIDADES if e not in por_especialidade],
    }


def agendar_consulta(
    paciente: str,
    medico: str,
    data_hora: str,
    convenio: str,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """Agenda uma consulta, validando se o horário ainda está livre.

    Args:
        paciente: Nome completo do paciente.
        medico: Nome do médico exatamente como retornado por consultar_especialistas.
        data_hora: Data e hora no formato "AAAA-MM-DD HH:MM" (ex.: "2026-12-03 14:00").
        convenio: Convênio do paciente ou "Particular".

    Returns:
        Em caso de sucesso: {"sucesso": True, "protocolo": ..., ...}.
        Em caso de erro: {"sucesso": False, "erro": <CÓDIGO>, "mensagem": ...} e, quando
        aplicável, "proximo_horario_disponivel" do MESMO médico, que deve ser oferecido
        ao paciente. Códigos: HORARIO_OCUPADO, HORARIO_INEXISTENTE, HORARIO_PASSADO,
        DATA_HORA_INVALIDA, MEDICO_NAO_ENCONTRADO, CONVENIO_NAO_ACEITO, PACIENTE_INVALIDO.
    """
    if len((paciente or "").strip()) < 2:
        return {"sucesso": False, "erro": "PACIENTE_INVALIDO",
                "mensagem": "Informe o nome do paciente."}

    candidatos = store.encontrar_medicos(medico)
    if len(candidatos) != 1:
        return {
            "sucesso": False,
            "erro": "MEDICO_NAO_ENCONTRADO",
            "mensagem": f"Médico '{medico}' não encontrado ou ambíguo.",
            "medicos_da_clinica": [m["nome"] for m in (candidatos or MEDICOS)],
        }
    med = candidatos[0]

    conv = store.normalizar_convenio(convenio)
    if not conv or conv not in med["convenios"]:
        return {
            "sucesso": False,
            "erro": "CONVENIO_NAO_ACEITO",
            "mensagem": f"{med['nome']} não atende pelo convênio '{convenio}'.",
            "convenios_aceitos": med["convenios"],
        }

    dt = store.parse_data_hora(data_hora)
    if dt is None:
        return {"sucesso": False, "erro": "DATA_HORA_INVALIDA",
                "mensagem": "Use o formato AAAA-MM-DD HH:MM (ex.: 2026-12-03 14:00)."}
    chave = dt.strftime(store.FORMATO_DATA_HORA)

    with store.LOCK:  # leitura + escrita atômicas: evita dois agendamentos no mesmo horário
        dados = store.carregar()
        agenda_medico = dados["horarios"][med["nome"]]
        proximos = store.horarios_livres(dados, med["nome"], depois_de=dt)
        proximo = proximos[0] if proximos else None
        if not proximo:  # nada depois do horário pedido: oferece o primeiro livre
            livres = store.horarios_livres(dados, med["nome"])
            proximo = livres[0] if livres else None

        if dt <= datetime.now():
            return {"sucesso": False, "erro": "HORARIO_PASSADO",
                    "mensagem": f"{chave} já passou.", "medico": med["nome"],
                    "proximo_horario_disponivel": proximo}
        if chave not in agenda_medico:
            return {"sucesso": False, "erro": "HORARIO_INEXISTENTE",
                    "mensagem": f"{med['nome']} não atende em {chave}.",
                    "medico": med["nome"], "proximo_horario_disponivel": proximo}
        if agenda_medico[chave] is not None:
            return {"sucesso": False, "erro": "HORARIO_OCUPADO",
                    "mensagem": f"O horário {chave} com {med['nome']} já está ocupado.",
                    "medico": med["nome"], "proximo_horario_disponivel": proximo}

        protocolo = store.ocupar_horario(dados, med, chave, paciente.strip(), conv)
        store.salvar(dados)

    if tool_context is not None:  # memória da sessão
        tool_context.state["paciente_nome"] = tool_context.state.get("paciente_nome") or paciente.strip()
        tool_context.state["paciente_convenio"] = conv
        tool_context.state["ultimo_protocolo"] = protocolo

    return {
        "sucesso": True,
        "protocolo": protocolo,
        "paciente": paciente.strip(),
        "medico": med["nome"],
        "especialidade": med["especialidade"],
        "data_hora": chave,
        "convenio": conv,
        "mensagem": "Consulta agendada. Chegue com 15 minutos de antecedência e traga documento"
                    + (" e carteirinha do convênio." if conv != "Particular" else "."),
    }


def cancelar_consulta(protocolo: str, tool_context: Optional[ToolContext] = None) -> bool:
    """Cancela uma consulta pelo protocolo e libera o horário na agenda.

    Args:
        protocolo: Código de protocolo da consulta (ex.: "CSI-20261202-AB12C").

    Returns:
        True se a consulta foi encontrada e cancelada; False se o protocolo não existe
        ou a consulta já estava cancelada.
    """
    protocolo = (protocolo or "").strip().upper()
    with store.LOCK:
        dados = store.carregar()
        consulta = dados["consultas"].get(protocolo)
        if not consulta or consulta["status"] != "agendada":
            return False
        consulta["status"] = "cancelada"
        consulta["cancelado_em"] = datetime.now().isoformat(timespec="seconds")
        slots = dados["horarios"].get(consulta["medico"], {})
        if slots.get(consulta["data_hora"]) == protocolo:
            slots[consulta["data_hora"]] = None
        store.salvar(dados)
    if tool_context is not None and tool_context.state.get("ultimo_protocolo") == protocolo:
        tool_context.state["ultimo_protocolo"] = None
    return True


def consultar_agendamentos_paciente(paciente: str) -> list:
    """Lista as consultas ATIVAS de um paciente (útil para remarcar/cancelar sem o protocolo).

    Args:
        paciente: Nome do paciente (busca parcial, sem diferenciar acentos/maiúsculas).

    Returns:
        Lista de consultas agendadas (protocolo, médico, especialidade, data_hora, convênio).
    """
    alvo = store.normalizar_texto(paciente)
    if len(alvo) < 3:
        return []
    dados = store.carregar()
    return [
        {k: c[k] for k in ("protocolo", "medico", "especialidade", "data_hora", "convenio")}
        for c in sorted(dados["consultas"].values(), key=lambda c: c["data_hora"])
        if c["status"] == "agendada" and alvo in store.normalizar_texto(c["paciente"])
    ]
