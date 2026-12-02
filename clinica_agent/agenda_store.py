"""Persistência da agenda da clínica em um arquivo JSON local.

Estrutura do arquivo::

    {
      "horarios":  {"<médico>": {"AAAA-MM-DD HH:MM": null | "<protocolo>"}},
      "consultas": {"<protocolo>": {...dados da consulta...}}
    }

Um horário com valor ``null`` está livre; com um protocolo, está ocupado.
"""

import json
import os
import random
import re
import string
import threading
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

from .dados import CONVENIOS, DIAS_UTEIS_AGENDA, ESPECIALIDADES, MEDICOS

FORMATO_DATA_HORA = "%Y-%m-%d %H:%M"
CAMINHO_PADRAO = Path(__file__).parent / "dados_runtime" / "agenda.json"

LOCK = threading.RLock()


# --------------------------------------------------------------------------- #
# Normalização de texto (entrada do usuário/LLM é livre)
# --------------------------------------------------------------------------- #
def normalizar_texto(texto: str) -> str:
    """Minúsculas, sem acentos e com espaços simples."""
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", texto.lower()).strip()


def normalizar_especialidade(texto: str) -> Optional[str]:
    n = normalizar_texto(texto)
    if not n:
        return None
    for oficial, termos in ESPECIALIDADES.items():
        if n == normalizar_texto(oficial) or any(t in n for t in termos):
            return oficial
    return None


def normalizar_convenio(texto: str) -> Optional[str]:
    """Retorna o nome oficial do convênio. Vazio é tratado como 'Particular'."""
    n = normalizar_texto(texto)
    if not n:
        return "Particular"
    for oficial, termos in CONVENIOS.items():
        if n == normalizar_texto(oficial) or any(t in n for t in termos):
            return oficial
    return None


def _sem_titulo(nome: str) -> str:
    return re.sub(r"^(dra|dr|doutora|doutor)\.?\s+", "", normalizar_texto(nome))


def encontrar_medicos(nome: str) -> list:
    """Busca médicos pelo nome (aceita 'Dr. Carlos', 'carlos mendes', 'Mendes'...)."""
    alvo = _sem_titulo(nome)
    if len(alvo) < 3:
        return []
    exatos = [m for m in MEDICOS if _sem_titulo(m["nome"]) == alvo]
    if exatos:
        return exatos
    return [m for m in MEDICOS if alvo in _sem_titulo(m["nome"])]


def parse_data_hora(texto: str) -> Optional[datetime]:
    texto = (texto or "").strip().replace("h", ":").replace("H", ":")
    texto = re.sub(r":$", ":00", texto)
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y às %H:%M",
                "%d/%m/%Y as %H:%M"):
        try:
            return datetime.strptime(texto, fmt)
        except ValueError:
            continue
    return None


# --------------------------------------------------------------------------- #
# Leitura / escrita
# --------------------------------------------------------------------------- #
def caminho_agenda() -> Path:
    return Path(os.environ.get("CLINICA_AGENDA_PATH") or CAMINHO_PADRAO)


def _proximos_dias_uteis(inicio: date, quantidade: int) -> list:
    dias, d = [], inicio
    while len(dias) < quantidade:
        d += timedelta(days=1)
        if d.weekday() < 5:
            dias.append(d)
    return dias


def _garantir_janela(dados: dict, hoje: Optional[date] = None) -> bool:
    """Abre na agenda os horários dos próximos dias úteis (idempotente)."""
    hoje = hoje or date.today()
    alterou = False
    for medico in MEDICOS:
        slots = dados["horarios"].setdefault(medico["nome"], {})
        for dia in _proximos_dias_uteis(hoje, DIAS_UTEIS_AGENDA):
            if dia.weekday() not in medico["dias"]:
                continue
            for hora in medico["horas"]:
                chave = f"{dia.isoformat()} {hora}"
                if chave not in slots:
                    slots[chave] = None
                    alterou = True
    return alterou


def gerar_protocolo(dados: dict) -> str:
    while True:
        sufixo = "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
        protocolo = f"CSI-{datetime.now():%Y%m%d}-{sufixo}"
        if protocolo not in dados["consultas"]:
            return protocolo


def ocupar_horario(dados: dict, medico: dict, chave: str, paciente: str, convenio: str,
                   protocolo: Optional[str] = None) -> str:
    protocolo = protocolo or gerar_protocolo(dados)
    dados["horarios"][medico["nome"]][chave] = protocolo
    dados["consultas"][protocolo] = {
        "protocolo": protocolo,
        "paciente": paciente,
        "medico": medico["nome"],
        "especialidade": medico["especialidade"],
        "data_hora": chave,
        "convenio": convenio,
        "status": "agendada",
        "criado_em": datetime.now().isoformat(timespec="seconds"),
    }
    return protocolo


def _agenda_inicial() -> dict:
    """Gera a agenda com alguns horários já ocupados por outros pacientes.

    O PRIMEIRO horário de cada médico sempre começa ocupado, o que facilita
    demonstrar a regra de 'horário ocupado -> sugerir o próximo'.
    """
    dados = {"horarios": {}, "consultas": {}}
    _garantir_janela(dados)
    rnd = random.Random(42)
    pacientes_ficticios = ["Maria Silva", "João Pereira", "Lúcia Andrade", "Pedro Santos", "Rita Gomes"]
    for medico in MEDICOS:
        chaves = sorted(dados["horarios"][medico["nome"]])
        ocupar = {chaves[0]} | {c for c in chaves[1:] if rnd.random() < 0.25}
        for i, chave in enumerate(sorted(ocupar)):
            ocupar_horario(dados, medico, chave, rnd.choice(pacientes_ficticios),
                           medico["convenios"][0],
                           protocolo=f"CSI-SEED-{medico['crm'][-5:]}{i:02d}")
    return dados


def carregar() -> dict:
    with LOCK:
        caminho = caminho_agenda()
        if caminho.exists():
            dados = json.loads(caminho.read_text(encoding="utf-8"))
            if _garantir_janela(dados):
                salvar(dados)
        else:
            dados = _agenda_inicial()
            salvar(dados)
        return dados


def salvar(dados: dict) -> None:
    with LOCK:
        caminho = caminho_agenda()
        caminho.parent.mkdir(parents=True, exist_ok=True)
        tmp = caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(caminho)


def resetar() -> dict:
    """Apaga a agenda atual e gera uma nova (usado pelo comando /reset do CLI e nos testes)."""
    with LOCK:
        dados = _agenda_inicial()
        salvar(dados)
        return dados


def horarios_livres(dados: dict, nome_medico: str, depois_de: Optional[datetime] = None) -> list:
    limite = max(depois_de or datetime.min, datetime.now())
    return [
        chave
        for chave, protocolo in sorted(dados["horarios"].get(nome_medico, {}).items())
        if protocolo is None and datetime.strptime(chave, FORMATO_DATA_HORA) > limite
    ]
