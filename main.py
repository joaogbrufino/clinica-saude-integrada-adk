"""CLI interativo da Clínica Saúde Integrada (loop while + Runner do ADK).

Uso:
    python main.py            # mostra respostas e as chamadas de ferramentas
    python main.py --quiet    # mostra só as respostas dos agentes
    python main.py --debug    # inclui os logs internos do ADK

Comandos durante a conversa:
    /estado   mostra a memória (state) da sessão
    /agenda   mostra o caminho do arquivo da agenda
    /reset    recria a agenda (apaga consultas marcadas)
    /sair     encerra

Cada conversa é gravada em logs/conversa_AAAAMMDD_HHMMSS.log
"""

import asyncio
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).parent
load_dotenv(RAIZ / "clinica_agent" / ".env")  # antes de importar o agente (lê CLINICA_MODEL)

from google.adk.runners import Runner  # noqa: E402
from google.adk.sessions import InMemorySessionService  # noqa: E402
from google.genai import types  # noqa: E402

from clinica_agent import agenda_store  # noqa: E402
from clinica_agent.agent import MODELO, root_agent  # noqa: E402

APP = "clinica_saude_integrada"
USUARIO = "paciente_cli"


class Log:
    def __init__(self, quiet: bool):
        self.quiet = quiet
        pasta = RAIZ / "logs"
        pasta.mkdir(exist_ok=True)
        self.arquivo = (pasta / f"conversa_{datetime.now():%Y%m%d_%H%M%S}.log").open("w", encoding="utf-8")

    def escrever(self, texto: str, tecnico: bool = False):
        self.arquivo.write(texto + "\n")
        self.arquivo.flush()
        if not (tecnico and self.quiet):
            print(texto)


def _resumir(obj, limite=300) -> str:
    texto = json.dumps(obj, ensure_ascii=False, default=str)
    return texto if len(texto) <= limite else texto[:limite] + "..."


async def main():
    quiet = "--quiet" in sys.argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if "--debug" not in sys.argv:  # logs internos do ADK só com --debug
        logging.getLogger("google_adk").setLevel(logging.CRITICAL)
    if "/" not in MODELO and not (os.getenv("GOOGLE_API_KEY") or os.getenv("GOOGLE_GENAI_USE_VERTEXAI")):
        print("AVISO: GOOGLE_API_KEY não definida (veja clinica_agent/.env.example). "
              "Só o guardrail de emergência funcionará sem ela.\n")

    sessoes = InMemorySessionService()
    runner = Runner(agent=root_agent, app_name=APP, session_service=sessoes)
    sessao = await sessoes.create_session(app_name=APP, user_id=USUARIO)
    log = Log(quiet)

    log.escrever(f"=== Clínica Saúde Integrada | modelo: {MODELO} | sessão: {sessao.id} ===", tecnico=True)
    log.escrever(f"=== agenda: {agenda_store.caminho_agenda()} ===", tecnico=True)
    print("Digite sua mensagem (/sair para encerrar, /estado para ver a memória da sessão).\n")

    autor_anterior = root_agent.name
    while True:
        try:
            entrada = input("Você: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not entrada:
            continue
        log.arquivo.write(f"Você: {entrada}\n")

        comando = entrada.lower()
        if comando in ("/sair", "sair", "/exit"):
            break
        if comando == "/estado":
            atual = await sessoes.get_session(app_name=APP, user_id=USUARIO, session_id=sessao.id)
            log.escrever(json.dumps(dict(atual.state), ensure_ascii=False, indent=2))
            continue
        if comando == "/agenda":
            log.escrever(str(agenda_store.caminho_agenda()))
            continue
        if comando == "/reset":
            agenda_store.resetar()
            log.escrever("[agenda recriada]")
            continue

        mensagem = types.Content(role="user", parts=[types.Part(text=entrada)])
        try:
            async for evento in runner.run_async(user_id=USUARIO, session_id=sessao.id, new_message=mensagem):
                if evento.author and evento.author not in ("user", autor_anterior):
                    log.escrever(f"   [roteamento] {autor_anterior} -> {evento.author}", tecnico=True)
                    autor_anterior = evento.author
                if not evento.content or not evento.content.parts or evento.partial:
                    continue
                for parte in evento.content.parts:
                    if parte.function_call:
                        fc = parte.function_call
                        log.escrever(f"   [tool] {evento.author} -> {fc.name}({_resumir(fc.args)})", tecnico=True)
                    elif parte.function_response:
                        fr = parte.function_response
                        log.escrever(f"   [retorno] {fr.name}: {_resumir(fr.response)}", tecnico=True)
                    elif parte.text and not getattr(parte, "thought", False):
                        log.escrever(f"{evento.author}: {parte.text.strip()}\n")
        except Exception as erro:  # erro de API/modelo não derruba o loop
            log.escrever(f"[erro] {type(erro).__name__}: {erro}")

    log.escrever("=== conversa encerrada ===", tecnico=True)
    print(f"Log salvo em {log.arquivo.name}")
    log.arquivo.close()


if __name__ == "__main__":
    asyncio.run(main())
