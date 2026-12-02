"""Testes das ferramentas e do guardrail (não chamam o LLM; rodam offline).

    python -m unittest discover -s tests -v
"""

import os
import tempfile
import unittest
from datetime import datetime

_TMP = tempfile.mkdtemp()
os.environ["CLINICA_AGENDA_PATH"] = os.path.join(_TMP, "agenda_teste.json")

from clinica_agent import agenda_store  # noqa: E402
from clinica_agent.guardrails import detectar_sinais_de_alerta  # noqa: E402
from clinica_agent.tools import (  # noqa: E402
    agendar_consulta,
    cancelar_consulta,
    consultar_agendamentos_paciente,
    consultar_especialistas,
    verificar_convenio,
)


class FerramentasAgendaTest(unittest.TestCase):
    def setUp(self):
        self.dados = agenda_store.resetar()

    def _primeiro_slot(self, medico):
        return sorted(self.dados["horarios"][medico])[0]

    def test_consultar_especialistas_filtra_por_convenio(self):
        res = consultar_especialistas("cardiologista", "unimed")
        self.assertEqual([m["medico"] for m in res], ["Dr. Carlos Mendes"])
        self.assertTrue(res[0]["horarios_livres"])
        self.assertEqual(consultar_especialistas("Neurologia", "Unimed"), [])  # Neuro só Amil/Particular
        self.assertEqual(len(consultar_especialistas("clínico geral", "")), 2)  # vazio = particular

    def test_horarios_livres_nao_incluem_ocupados(self):
        ocupado = self._primeiro_slot("Dr. Carlos Mendes")
        livres = consultar_especialistas("Cardiologia", "Particular")[0]["horarios_livres"]
        self.assertNotIn(ocupado, livres)

    def test_agendar_e_cancelar(self):
        livre = consultar_especialistas("Dermatologia", "Amil")[0]["horarios_livres"][0]
        r = agendar_consulta("Fulano de Tal", "Dra. Beatriz", livre, "amil")
        self.assertTrue(r["sucesso"], r)
        self.assertTrue(r["protocolo"].startswith("CSI-"))
        self.assertNotIn(livre, consultar_especialistas("Dermatologia", "Amil")[0]["horarios_livres"])
        self.assertEqual(consultar_agendamentos_paciente("fulano")[0]["protocolo"], r["protocolo"])

        self.assertTrue(cancelar_consulta(r["protocolo"].lower()))
        self.assertIn(livre, consultar_especialistas("Dermatologia", "Amil")[0]["horarios_livres"])
        self.assertFalse(cancelar_consulta(r["protocolo"]))  # já cancelada
        self.assertFalse(cancelar_consulta("CSI-NAO-EXISTE"))

    def test_horario_ocupado_sugere_proximo_do_mesmo_medico(self):
        ocupado = self._primeiro_slot("Dr. Carlos Mendes")
        r = agendar_consulta("Ana", "Carlos Mendes", ocupado, "Particular")
        self.assertFalse(r["sucesso"])
        self.assertEqual(r["erro"], "HORARIO_OCUPADO")
        esperado = consultar_especialistas("Cardiologia", "Particular")[0]["horarios_livres"][0]
        self.assertEqual(r["proximo_horario_disponivel"], esperado)
        self.assertGreater(r["proximo_horario_disponivel"], ocupado)

    def test_mesmo_horario_nao_pode_ser_agendado_duas_vezes(self):
        livre = consultar_especialistas("Ortopedia", "Unimed")[0]["horarios_livres"][0]
        self.assertTrue(agendar_consulta("Paciente A", "Dr. Rafael Lima", livre, "Unimed")["sucesso"])
        r = agendar_consulta("Paciente B", "Dr. Rafael Lima", livre, "Unimed")
        self.assertEqual(r["erro"], "HORARIO_OCUPADO")

    def test_validacoes(self):
        livre = consultar_especialistas("Cardiologia", "Unimed")[0]["horarios_livres"][0]
        self.assertEqual(agendar_consulta("Ana", "Dr. Fulano", livre, "Unimed")["erro"], "MEDICO_NAO_ENCONTRADO")
        self.assertEqual(agendar_consulta("Ana", "Carlos", livre, "Amil")["erro"], "CONVENIO_NAO_ACEITO")
        self.assertEqual(agendar_consulta("Ana", "Carlos", "amanhã", "Unimed")["erro"], "DATA_HORA_INVALIDA")
        dia = livre.split()[0]
        self.assertEqual(agendar_consulta("Ana", "Carlos", f"{dia} 03:00", "Unimed")["erro"], "HORARIO_INEXISTENTE")
        self.assertEqual(agendar_consulta("Ana", "Carlos", "2020-01-01 14:00", "Unimed")["erro"], "HORARIO_PASSADO")
        # formato brasileiro também é aceito
        dt = datetime.strptime(livre, "%Y-%m-%d %H:%M")
        self.assertTrue(agendar_consulta("Ana", "Carlos", f"{dt:%d/%m/%Y} {dt:%H}h", "Unimed")["sucesso"])

    def test_verificar_convenio(self):
        self.assertFalse(verificar_convenio("Hapvida")["aceito"])
        amil = verificar_convenio("amil")
        self.assertTrue(amil["aceito"])
        self.assertIn("Cardiologia", amil["especialidades_nao_cobertas"])


class GuardrailTest(unittest.TestCase):
    def test_detecta_emergencias(self):
        for frase in [
            "Estou com uma dor no peito muito forte",
            "meu pai está com falta de ar e os lábios roxos",
            "Não consigo respirar direito",
            "acho que é um AVC, a boca ficou torta",
            "minha filha teve uma convulsão",
            "penso em me matar",
        ]:
            self.assertTrue(detectar_sinais_de_alerta(frase), frase)

    def test_nao_dispara_em_casos_comuns_ou_negados(self):
        for frase in [
            "Estou com manchas na pele e coceira",
            "Não tenho dor no peito, só dor de cabeça",
            "dor no joelho há duas semanas",
            "quero marcar um cardiologista para check-up",
        ]:
            self.assertEqual(detectar_sinais_de_alerta(frase), [], frase)


if __name__ == "__main__":
    unittest.main()
