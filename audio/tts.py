import asyncio
import concurrent.futures
import gc
import hashlib
import os
import random
import re
import tempfile
import textwrap
import threading

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import edge_tts
import pygame
import pyttsx3

from core.config import NEURAL_VOICE, TTS_CACHE_DIR, USE_NEURAL_VOICE, USE_TTS_CACHE, VOICE_INDEX
from core import state
from audio import wake_word
from core.text_utils import normalize_text

_mixer_ready = False


def _ensure_mixer():
    global _mixer_ready
    if not _mixer_ready:
        pygame.mixer.init()
        _mixer_ready = True


_MAX_CACHE_FILES = 500


def _cache_path(text):
    key = hashlib.sha1(f"{NEURAL_VOICE}|{text}".encode("utf-8")).hexdigest()
    return os.path.join(TTS_CACHE_DIR, f"{key}.mp3")


def _evict_oldest_cache_files():
    try:
        entries = [os.path.join(TTS_CACHE_DIR, name) for name in os.listdir(TTS_CACHE_DIR)]
    except OSError:
        return
    if len(entries) <= _MAX_CACHE_FILES:
        return
    entries.sort(key=lambda path: os.path.getmtime(path))
    for path in entries[: len(entries) - _MAX_CACHE_FILES]:
        try:
            os.remove(path)
        except OSError:
            pass


async def _synthesize(text, audio_path):
    communicate = edge_tts.Communicate(text, voice=NEURAL_VOICE)
    await communicate.save(audio_path)


def _watch_for_interrupt(done, interrupted, allow_word):
    """Enquanto ele fala: duas palmas (ou "Nico") param o áudio na hora."""
    try:
        keep_going = lambda: not done.is_set() and state.is_mic_enabled()
        if wake_word.listen_for_wake_word(keep_going=keep_going, allow_word=allow_word) and not done.is_set():
            interrupted.set()
            pygame.mixer.music.stop()
            print("Speech interrupted by the user.")
    except Exception as error:
        print("Interrupt listener failed:", error)


def _play(audio_path):
    _ensure_mixer()
    while pygame.mixer.music.get_busy():  # deixa o "Hum..." (play_ack) terminar
        pygame.time.wait(20)
    pygame.mixer.music.load(audio_path)
    pygame.mixer.music.play()
    try:
        while pygame.mixer.music.get_busy():
            pygame.time.wait(100)
    finally:
        pygame.mixer.music.unload()


# Frases de até ~200 caracteres; a primeira até ~90, porque o edge-tts só
# devolve o áudio no fim (medido: ~1,3s pra uma palavra, ~2,9s pra 86
# caracteres). O resto é gerado enquanto ela toca.
_SENTENCE_RE = re.compile(r"(?<=[.!?…])\s+")


def _split_sentences(text, max_chars=200):
    chunks = []
    for sentence in _SENTENCE_RE.split(text.strip()):
        if chunks and len(chunks[-1]) < 40:
            chunks[-1] += " " + sentence  # junta frases muito curtas ("Claro. Pronto.")
        elif sentence:
            chunks.append(sentence)
    # Frase longa quebra entre palavras (não no meio delas), e pedaço sem
    # nenhuma letra/número (ex.: só ".") é descartado: o edge-tts falha nele.
    pieces = [piece for chunk in chunks for piece in textwrap.wrap(chunk, max_chars)]
    if pieces and len(pieces[0]) > 90:
        first = pieces[0]
        cut = first.find(", ", 15, 90)  # corta numa vírgula, se der
        head = first[: cut + 1] if cut > 0 else textwrap.wrap(first, 90)[0]
        pieces[0:1] = [head, first[len(head):].strip()]
    return [piece for piece in pieces if any(ch.isalnum() for ch in piece)] or [text]


_check = _split_sentences("palavra " * 40 + "fim .")
assert len(_check) == 3 and len(_check[0]) <= 90 and all(len(p) <= 200 and p.split()[-1] in ("palavra", "fim", ".") for p in _check)
assert " ".join(_check).split() == ("palavra " * 40 + "fim .").split()  # nenhuma palavra cortada
assert _split_sentences("Uma frase longa o bastante para ficar sozinha aqui. .") == [
    "Uma frase longa o bastante para ficar sozinha aqui."]


def _synthesize_chunk(chunk):
    """Devolve (caminho do mp3, se é temporário). Frases repetidas vêm do
    cache em disco e pulam a rede."""
    if USE_TTS_CACHE:
        path = _cache_path(chunk)
        if os.path.exists(path):
            return path, False
        os.makedirs(TTS_CACHE_DIR, exist_ok=True)
        try:
            asyncio.run(_synthesize(chunk, path))
        except Exception:
            if os.path.exists(path):
                os.remove(path)
            raise
        _evict_oldest_cache_files()
        return path, False
    fd, path = tempfile.mkstemp(suffix=".mp3")
    os.close(fd)
    asyncio.run(_synthesize(chunk, path))
    return path, True


def _speak_neural(text):
    chunks = _split_sentences(text)
    done, interrupted = threading.Event(), threading.Event()
    watcher = None
    if state.is_mic_enabled() and wake_word.is_available():
        # Se a própria resposta diz "Nico", só as palmas interrompem.
        allow_word = "nico" not in normalize_text(text)
        watcher = threading.Thread(
            target=_watch_for_interrupt, args=(done, interrupted, allow_word), daemon=True
        )
        watcher.start()
    # Dois workers: a 2ª frase (mais longa) começa junto com a 1ª (curta),
    # senão ficaria um silêncio entre elas. Tocam sempre em ordem.
    executor = concurrent.futures.ThreadPoolExecutor(max_workers=2)
    futures = [executor.submit(_synthesize_chunk, chunk) for chunk in chunks]
    try:
        for index, future in enumerate(futures):
            try:
                path, temporary = future.result()
            except Exception:
                if index == 0:
                    raise  # nada foi falado ainda: speak() cai na voz local
                print("Neural voice failed mid-answer; finishing with the local voice.")
                state.set_bubble(" ".join(chunks[index:]), _SPEAKING)
                _speak_local(" ".join(chunks[index:]))
                return
            try:
                if not interrupted.is_set():
                    state.set_bubble(chunks[index], _SPEAKING)  # balão acompanha a frase falada
                    _play(path)
            finally:
                if temporary:
                    try:
                        os.remove(path)
                    except OSError:
                        pass
            if interrupted.is_set():
                return
    finally:
        done.set()
        for future in futures:
            future.cancel()
        executor.shutdown(wait=False)
        if watcher:
            watcher.join(timeout=1)  # libera o microfone antes do próximo comando


_ACKS = ("Hum...", "Deixa eu ver.", "Um instante.")


def play_ack():
    """Toca um "Hum..." curto sem esperar terminar, pra não ficar mudo
    enquanto a resposta é buscada. Vem do cache em disco (a rede só é usada
    na primeira vez de cada frase)."""
    if not USE_NEURAL_VOICE:
        return
    try:
        path, _temporary = _synthesize_chunk(random.choice(_ACKS))
        _ensure_mixer()
        pygame.mixer.music.load(path)
        pygame.mixer.music.play()
    except Exception as error:
        print("Ack sound failed:", error)


def _speak_local(text):
    voice_engine = pyttsx3.init()
    voices = voice_engine.getProperty("voices")
    voice_engine.setProperty("voice", voices[VOICE_INDEX].id)
    voice_engine.say(text)
    voice_engine.runAndWait()
    voice_engine.stop()
    del voice_engine
    gc.collect()


def strip_markdown(text):
    """Tira símbolos de formatação (**, #, ---, `, |) que a voz leria em voz alta."""
    text = re.sub(r"^\s*(-{3,}|#+\s*)", "", text, flags=re.MULTILINE)
    return re.sub(r"[*`|#]+", "", text).strip()


assert strip_markdown("**DER** – x\n---\n## Título") == "DER – x\n\nTítulo"


_SPEAKING = 3600  # o balão fica aberto enquanto a voz fala; o fim é marcado no finally


def speak(text, set_status):
    text = strip_markdown(text)
    set_status("Falando")
    try:
        if USE_NEURAL_VOICE:
            try:
                _speak_neural(text)
                return
            except Exception as error:
                print("Neural voice unavailable, falling back to local voice:", error)

        state.set_bubble(text, _SPEAKING)
        _speak_local(text)
    finally:
        # Deixa a última frase mais 4 segundos na tela depois que a voz termina.
        state.set_bubble(state.get_bubble(), 4)
        set_status("Pensando" if state.is_mic_enabled() else "Pausado")
