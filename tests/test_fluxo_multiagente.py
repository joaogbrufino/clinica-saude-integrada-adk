"""Teste de ponta a ponta da orquestração (Runner + 2 agentes + tools + state).

Usa um LLM *roteirizado* (sem rede/API key) no lugar do Gemini, para provar que:
  - a triagem grava dados no state e transfere para o agente de agenda;
  - o agente de agenda recebe nome/convênio da memória (não precisa perguntar);
  - horário ocupado gera erro tratado com sugestão do próximo horário;
  - a conversa continua no agente de agenda no turno seguinte;
  - o guardrail de emergência responde SEM chamar o LLM.
"""

import os
import tempfile
import unittest
from typing import Any, AsyncGenerator

os.environ["CLINICA_AGENDA_PATH"] = os.path.join(tempfile.mkdtemp(), "agenda_fluxo.json")

from google.adk.models import BaseLlm, LlmRequest, LlmResponse  # noqa: E402
from google.adk.runners import Runner  # noqa: E402
from google.adk.sessions import InMemorySessionService  # noqa: E402
from google.genai import types  # noqa: E402

from clinica_agent import agenda_store  # noqa: E402
from clinica_agent.agent import agente_agenda, root_agent  # noqa: E402


def _chamada(_ferramenta, **args):
    return LlmResponse(content=types.Content(
        role="model", parts=[types.Part(function_call=types.FunctionCall(name=_ferramenta, args=args))]))


def _texto(t):
    return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=t)]))


class LlmRoteirizado(BaseLlm):
    model: str = "roteirizado"
    roteiro: list = []
    pedidos: list = []

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, Any]:
        self.pedidos.append(llm_request)
        yield self.roteiro.pop(0)


class FluxoMultiagenteTest(unittest.IsolatedAsyncioTestCase):
    async def test_fluxo_completo(self):
        dados = agenda_store.resetar()
        slots = sorted(dados["horarios"]["Dr. Carlos Mendes"])
        ocupado = slots[0]  # o primeiro horário de cada médico nasce ocupado
        proximo = agenda_store.horarios_livres(dados, "Dr. Carlos Mendes", depois_de=None)[0]

        llm = LlmRoteirizado(roteiro=[
            # turno 1 (triagem)
            _chamada("registrar_dados_paciente", nome="Maria Souza", convenio="Unimed",
                     sintomas="palpitações ao subir escadas", especialidade_sugerida="Cardiologia"),
            _texto("Obrigada, Maria. Pelo que relatou, o indicado é Cardiologia. Deseja agendar?"),
            # turno 2 (triagem transfere -> agenda tenta horário ocupado)
            _chamada("transfer_to_agent", agent_name="agente_agenda"),
            _chamada("agendar_consulta", paciente="Maria Souza", medico="Dr. Carlos Mendes",
                     data_hora=ocupado, convenio="Unimed"),
            _texto(f"Esse horário está ocupado. O próximo livre com o Dr. Carlos é {proximo}. Confirmo?"),
            # turno 3 (já no agente de agenda)
            _chamada("agendar_consulta", paciente="Maria Souza", medico="Dr. Carlos Mendes",
                     data_hora=proximo, convenio="Unimed"),
            _texto("Consulta confirmada!"),
        ])
        agenda = agente_agenda.model_copy(update={"model": llm})
        triagem = root_agent.model_copy(update={"model": llm, "sub_agents": [agenda]})
        agenda.parent_agent = triagem

        sessoes = InMemorySessionService()
        runner = Runner(agent=triagem, app_name="teste", session_service=sessoes)
        sessao = await sessoes.create_session(app_name="teste", user_id="u")

        async def enviar(texto):
            eventos = []
            async for e in runner.run_async(
                user_id="u", session_id=sessao.id,
                new_message=types.Content(role="user", parts=[types.Part(text=texto)]),
            ):
                eventos.append(e)
            return eventos

        def respostas(eventos, nome):
            return [p.function_response.response for e in eventos for p in (e.content.parts or [])
                    if e.content and p.function_response and p.function_response.name == nome]

        # Turno 1: triagem registra dados no state
        await enviar("Oi, sou Maria Souza, tenho Unimed e sinto palpitações quando subo escadas")
        estado = (await sessoes.get_session(app_name="teste", user_id="u", session_id=sessao.id)).state
        self.assertEqual(estado["paciente_nome"], "Maria Souza")
        self.assertEqual(estado["especialidade_sugerida"], "Cardiologia")

        # Turno 2: transferência + horário ocupado
        eventos = await enviar(f"Quero marcar com o Dr. Carlos em {ocupado}")
        self.assertIn("agente_agenda", {e.author for e in eventos})
        erro = respostas(eventos, "agendar_consulta")[0]
        self.assertEqual(erro["erro"], "HORARIO_OCUPADO")
        self.assertEqual(erro["proximo_horario_disponivel"], proximo)
        # o system prompt do agente de agenda já contém os dados coletados na triagem
        instrucao_agenda = str(llm.pedidos[3].config.system_instruction)
        self.assertIn("Maria Souza", instrucao_agenda)
        self.assertIn("Unimed", instrucao_agenda)
        self.assertIn("Cardiologia", instrucao_agenda)

        # Turno 3: o runner continua no agente de agenda
        eventos = await enviar("Pode ser nesse horário")
        self.assertEqual({e.author for e in eventos} - {"user"}, {"agente_agenda"})
        ok = respostas(eventos, "agendar_consulta")[0]
        self.assertTrue(ok["sucesso"])
        estado = (await sessoes.get_session(app_name="teste", user_id="u", session_id=sessao.id)).state
        self.assertEqual(estado["ultimo_protocolo"], ok["protocolo"])

        # Turno 4: emergência -> guardrail responde sem consultar o LLM
        chamadas_antes = len(llm.pedidos)
        eventos = await enviar("Agora estou com uma dor no peito forte e falta de ar")
        texto = " ".join(p.text for e in eventos for p in (e.content.parts or []) if e.content and p.text)
        self.assertIn("SAMU", texto)
        self.assertEqual(len(llm.pedidos), chamadas_antes)
        self.assertEqual(llm.roteiro, [])


if __name__ == "__main__":
    unittest.main()
