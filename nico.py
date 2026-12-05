import sys
import threading

# A saída do Windows usa cp1252, que não tem caracteres como o hífen U+2011
# que a IA às vezes escreve ("AZ‑900"). Um print() desses derrubava o ciclo
# de voz ("Erro - tentando novamente") antes de a resposta ser falada.
for _stream in (sys.stdout, sys.stderr):
    if _stream is not None and hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from core import state
from core.config import REMINDER_CHECK_INTERVAL_SECONDS, SECURITY_CHECK_INTERVAL_SECONDS
from core.database import backup_loop, create_table
from ui.desktop_app import open_desktop_window
from integrations.reminders import reminder_loop
from integrations.security_monitor import security_monitor_loop
from brain import documents
from audio import speech_to_text
from audio.voice import voice_loop
from audio import wake_word
from ui.web_server import run_web_server

WEB_PORT = 5000


def _start_background_services():
    voice_thread = threading.Thread(
        target=voice_loop,
        args=(state.conversation_history, state.set_status),
        daemon=True,
    )
    voice_thread.start()

    reminder_thread = threading.Thread(
        target=reminder_loop,
        args=(state.set_status, REMINDER_CHECK_INTERVAL_SECONDS),
        daemon=True,
    )
    reminder_thread.start()

    security_thread = threading.Thread(
        target=security_monitor_loop,
        args=(SECURITY_CHECK_INTERVAL_SECONDS, _show_security_alert),
        daemon=True,
    )
    security_thread.start()

    # Carrega o modelo Whisper antecipadamente - sem isso, o primeiro
    # comando real pagaria o custo de carregar o modelo (alguns segundos,
    # ou mais de um minuto se precisar baixá-lo na primeira vez) bem no
    # meio da fala do usuário.
    whisper_thread = threading.Thread(target=speech_to_text.preload, daemon=True)
    whisper_thread.start()

    threading.Thread(target=backup_loop, daemon=True).start()
    # Lê os documentos do Drive uma vez agora, pra primeira pergunta não esperar.
    threading.Thread(target=documents.search_documents, args=("nico",), daemon=True).start()


def _show_security_alert(message):
    if message.startswith("Norton e Firewall voltaram"):
        state.set_status(f"Proteção restaurada: {message}")
    else:
        state.set_status(f"Alerta de segurança: {message}")
    # Sem abrir o HUD: o robozinho fica vermelho (ui/web/pet.js) até clicar nele.


def main():
    create_table()

    local_wake_ready = wake_word.is_available()
    if local_wake_ready:
        state.set_mic_enabled(True)
        state.set_status("Ouvindo")
    else:
        state.set_mic_enabled(False)
        state.set_status("Erro - configure a wake word local")

    web_thread = threading.Thread(
        target=run_web_server,
        kwargs={"host": "127.0.0.1", "port": WEB_PORT},
        daemon=True,
    )
    web_thread.start()

    open_desktop_window(
        f"http://127.0.0.1:{WEB_PORT}/",
        hidden=True,  # o HUD só abre clicando no robozinho
        on_ready=_start_background_services,
    )


if __name__ == "__main__":
    main()
