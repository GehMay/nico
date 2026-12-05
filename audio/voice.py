import time

import requests
import speech_recognition as sr

from core import state
from ui.desktop_app import set_pet_listening
from audio import speaker_id
from audio import speech_to_text
from audio import wake_word
from brain.commands import classify_command, handle_command, resolve_clarification
from core.config import (
    ENROLL_VOICE_TRIGGERS,
    INCOMPLETE_TRAILING_WORDS,
    RECOGNIZER_PAUSE_THRESHOLD_SECONDS,
    WAKE_WORD_ALIASES,
    WAKE_WORDS,
)
from core.text_utils import normalize_text, strip_request_wrapper
from audio.tts import play_ack, speak

recognizer = sr.Recognizer()
recognizer.pause_threshold = RECOGNIZER_PAUSE_THRESHOLD_SECONDS


def is_wake_word(text):
    normalized = normalize_text(text)
    if not normalized:
        return False

    tokens = normalized.split()
    for token in tokens:
        if token in WAKE_WORDS:
            return True
        alias = WAKE_WORD_ALIASES.get(token)
        if alias in WAKE_WORDS:
            return True

    return False


def _listen_once(set_status, timeout, phrase_time_limit=None, verify_speaker=False, adjust=True):
    with sr.Microphone() as source:
        set_status("Ouvindo")
        if adjust:  # na continuação de uma frase não dá pra perder esse meio segundo
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
        audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
    if not state.is_mic_enabled():
        set_status("Pausado")
        return ""

    pcm16k = audio.get_raw_data(convert_rate=16000, convert_width=2)

    if verify_speaker and speaker_id.has_profile():
        if speaker_id.matches_profile(pcm16k) is False:
            print("Áudio ignorado: a voz não corresponde ao perfil cadastrado.")
            return ""

    set_status("Pensando")

    text = speech_to_text.transcribe_groq(audio.get_wav_data(convert_rate=16000, convert_width=2))
    if text is not None:
        if text:
            return text
        raise sr.UnknownValueError()

    if speech_to_text.is_available():
        # Whisper local entende nomes/palavras em inglês misturados na
        # frase em português numa só passada - substitui a transcrição por
        # nuvem (Google) quando disponível.
        text = speech_to_text.transcribe_pcm16k(pcm16k)
        if text:
            return text
        raise sr.UnknownValueError()

    try:
        return recognizer.recognize_google(audio, language="pt-BR")
    except sr.UnknownValueError:
        # O português não entendeu nada - tenta em inglês antes de desistir.
        # Isso ajuda com nomes de empresas/produtos em inglês que não têm
        # nenhum encaixe fonético plausível em português (a API gratuita do
        # Google só aceita um idioma por chamada, não dá pra misturar os
        # dois numa frase só). Só usado se o Whisper local não estiver
        # disponível - é o caminho antigo, mantido como alternativa.
        return recognizer.recognize_google(audio, language="en-US")


def voice_cycle(conversation_history, set_status):
    if not wake_word.is_available():
        status = "Erro - configure a wake word local"
        if state.is_mic_enabled() or state.get_status() != status:
            state.set_mic_enabled(False)
            set_status(status)
        time.sleep(2)
        return

    if not state.is_mic_enabled():
        # Microfone pausado pelo botão do HUD - não abre o microfone nem
        # manda nada pra nuvem enquanto estiver assim.
        active_statuses = {
            "Pensando", "Falando", "Pesquisando", "Lendo documentos",
            "Aguardando aprovação", "Executando ação",
            "Erro - configure a wake word local",
            "Erro - falha na wake word local",
        }
        if state.get_status() not in active_statuses:
            set_status("Pausado")
        time.sleep(0.5)
        return

    try:
        activated = wake_word.listen_for_wake_word(set_status)
    except Exception as error:
        print("Local wake-word detection failed; microphone disabled without cloud fallback:", error)
        state.set_mic_enabled(False)
        set_status("Erro - falha na wake word local")
        return

    if not activated:
        set_status("Pausado")
        return

    # O HUD só abre clicando no robozinho; aqui ele só para e "escuta".
    set_pet_listening(True)
    try:
        _command_loop(conversation_history, set_status)
    finally:
        set_pet_listening(False)


def _command_loop(conversation_history, set_status):
    speak("Sim, estou ouvindo.", set_status)

    while True:
        try:
            command_text = _listen_once(set_status, timeout=10, verify_speaker=True)
        except sr.WaitTimeoutError:
            print("No command for 10 seconds. Waiting for wake word.")
            break
        except sr.UnknownValueError:
            print("I didn't understand that command.")
            continue
        except sr.RequestException as error:
            print("Speech recognition service unavailable:", error)
            speak("Não consigo acessar o serviço de reconhecimento de voz agora.", set_status)
            break

        # Pausa curta pra responder rápido; se a frase parou numa palavra
        # solta ("e", "de", "o"...), a pessoa só estava pensando: escuta o resto.
        while normalize_text(command_text).split()[-1:] and                 normalize_text(command_text).split()[-1] in INCOMPLETE_TRAILING_WORDS:
            try:
                rest = _listen_once(set_status, timeout=4, verify_speaker=True, adjust=False)
            except (sr.WaitTimeoutError, sr.UnknownValueError, sr.RequestException):
                break
            if not rest:
                break
            command_text = f"{command_text} {rest}"

        print("Heard the command:", repr(command_text))

        if not command_text or not command_text.strip():
            if not state.is_mic_enabled():
                break
            continue

        if any(trigger in normalize_text(command_text) for trigger in ENROLL_VOICE_TRIGGERS):
            if speaker_id.is_available():
                speaker_id.enroll_from_microphone(set_status, speak)
            else:
                speak(
                    "Não consigo cadastrar sua voz agora - falta o modelo de "
                    "identificação de locutor.",
                    set_status,
                )
            continue

        if len(normalize_text(command_text).split()) > 2 and                 classify_command(strip_request_wrapper(command_text)[0]) == "LLM":
            play_ack()  # "Hum..." na hora, enquanto a resposta é buscada

        try:
            result = handle_command(command_text, conversation_history)

            if result.kind in {"RESEARCH_CLARIFY", "DOCUMENT_UPDATE_CLARIFY"}:
                while result.kind in {"RESEARCH_CLARIFY", "DOCUMENT_UPDATE_CLARIFY"}:
                    speak(result.text, set_status)
                    try:
                        reply_text = _listen_once(set_status, timeout=20)
                    except (sr.WaitTimeoutError, sr.UnknownValueError, sr.RequestException):
                        result = None
                        break
                    result = handle_command(reply_text, conversation_history)

                if result is not None:
                    print("Final answer:", repr(result.text))
                    conversation_history.append((command_text, result.text))
                    speak(result.text, set_status)

            elif result.kind == "CLARIFY":
                speak(result.text, set_status)
                try:
                    reply_text = _listen_once(set_status, timeout=8)
                except (sr.WaitTimeoutError, sr.UnknownValueError, sr.RequestException):
                    reply_text = ""
                answer = resolve_clarification(
                    reply_text, result.candidates, command_text, conversation_history
                )
                print("Final answer:", repr(answer))
                conversation_history.append((command_text, answer))
                speak(answer, set_status)

            elif result.kind == "INCOMPLETE":
                print("Incomplete command:", repr(command_text))
                conversation_history.append((command_text, result.text))
                speak(result.text, set_status)

            else:
                print("Final answer:", repr(result.text))
                conversation_history.append((command_text, result.text))
                speak(result.text, set_status)

        except requests.RequestException as error:
            print("Ollama request failed:", error)
            speak("Não consigo acessar meu modelo de linguagem local agora.", set_status)


def voice_loop(conversation_history, set_status):
    while True:
        try:
            voice_cycle(conversation_history, set_status)
        except Exception as error:
            print("Unexpected error in voice cycle:", error)
            set_status("Erro - tentando novamente")
            time.sleep(2)
