import io
import ctypes
import datetime
import difflib
import os
import subprocess
import webbrowser
from urllib.parse import quote

import psutil
from PIL import ImageGrab

from core.config import APP_SHORTCUTS, SCREENSHOT_FOLDER, SITE_SHORTCUTS, WORK_MODES
from core.text_utils import normalize_text

# Palavras de preenchimento que aparecem em pedidos falados ("abra o MEU
# instagram") mas não fazem parte do nome do app/site em si.
_FILLER_WORDS = {"o", "a", "os", "as", "meu", "minha", "meus", "minhas", "favor"}
_DOCUMENTATION_URLS = {
    "python": "https://docs.python.org/3/",
    "javascript": "https://developer.mozilla.org/en-US/docs/Web/JavaScript",
    "typescript": "https://www.typescriptlang.org/docs/",
    "flask": "https://flask.palletsprojects.com/",
    "django": "https://docs.djangoproject.com/",
    "sqlite": "https://www.sqlite.org/docs.html",
    "ollama": "https://docs.ollama.com/",
}

# Cutoff de similaridade (0 a 1) para aceitar um nome parecido mas não
# idêntico (ex.: "instragram" reconhecido em vez de "instagram") como o
# app/site certo, em vez de cair direto numa busca no Google.
_FUZZY_MATCH_CUTOFF = 0.75


def _clean_target_name(name):
    tokens = [token for token in name.split() if token not in _FILLER_WORDS]
    return " ".join(tokens) if tokens else name


def _resolve_known_name(name):
    """Acha o nome mais parecido em APP_SHORTCUTS/SITE_SHORTCUTS, tolerando
    pequenos erros de reconhecimento de voz. Retorna o nome corrigido, ou o
    nome original se nada parecido o suficiente for encontrado.
    """
    known_names = list(APP_SHORTCUTS) + list(SITE_SHORTCUTS)
    matches = difflib.get_close_matches(name, known_names, n=1, cutoff=_FUZZY_MATCH_CUTOFF)
    return matches[0] if matches else name

# Códigos de tecla virtual do Windows para as teclas de mídia de volume.
# Não precisa de nenhuma biblioteca extra - é só a API do Windows via ctypes.
_VK_VOLUME_MUTE = 0xAD
_VK_VOLUME_DOWN = 0xAE
_VK_VOLUME_UP = 0xAF
_VK_MEDIA_NEXT = 0xB0
_VK_MEDIA_PREV = 0xB1
_VK_MEDIA_PLAY_PAUSE = 0xB3
_KEYEVENTF_KEYUP = 0x0002


def _press_media_key(vk_code):
    ctypes.windll.user32.keybd_event(vk_code, 0, 0, 0)
    ctypes.windll.user32.keybd_event(vk_code, 0, _KEYEVENTF_KEYUP, 0)


def _press_combo(*vk_codes):
    """Aperta as teclas em ordem e solta na ordem inversa (ex.: Win+D)."""
    for vk_code in vk_codes:
        ctypes.windll.user32.keybd_event(vk_code, 0, 0, 0)
    for vk_code in reversed(vk_codes):
        ctypes.windll.user32.keybd_event(vk_code, 0, _KEYEVENTF_KEYUP, 0)


def show_desktop():
    _press_combo(0x5B, 0x44)  # Win+D (de novo traz as janelas de volta)


def switch_window():
    _press_combo(0x12, 0x09)  # Alt+Tab: volta pra janela anterior


def volume_up():
    _press_media_key(_VK_VOLUME_UP)


def volume_down():
    _press_media_key(_VK_VOLUME_DOWN)


def volume_mute():
    _press_media_key(_VK_VOLUME_MUTE)


def media_next():
    _press_media_key(_VK_MEDIA_NEXT)


def media_previous():
    _press_media_key(_VK_MEDIA_PREV)


def media_play_pause():
    _press_media_key(_VK_MEDIA_PLAY_PAUSE)


def get_clipboard_text():
    """Texto atual da área de transferência ("" se não houver texto)."""
    import win32clipboard

    win32clipboard.OpenClipboard()
    try:
        if not win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_UNICODETEXT):
            return ""
        return win32clipboard.GetClipboardData(win32clipboard.CF_UNICODETEXT) or ""
    finally:
        win32clipboard.CloseClipboard()


def grab_screen_jpeg(max_width=1600):
    """Print da tela inteira em JPEG, só em memória (não salva em disco)."""
    image = ImageGrab.grab()
    if image.width > max_width:
        image = image.resize((max_width, round(image.height * max_width / image.width)))
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, format="JPEG", quality=80)
    return buffer.getvalue()


def open_target(spoken_name):
    """Abre um app conhecido, um site conhecido, ou cai numa busca no
    Google com o nome falado. Retorna uma frase descrevendo o que fez.
    """
    name = _clean_target_name(spoken_name.strip().lower())
    name = _resolve_known_name(name)

    if name in APP_SHORTCUTS:
        command = APP_SHORTCUTS[name]
        try:
            if command.endswith(":"):
                os.startfile(command)
            else:
                subprocess.Popen([command], shell=False)
            return f"Abrindo {name}."
        except OSError as error:
            return f"Não consegui abrir {name}: {error}"

    if name in SITE_SHORTCUTS:
        url = SITE_SHORTCUTS[name]
        if url is None:
            webbrowser.open("about:blank")
        else:
            webbrowser.open(url)
        return f"Abrindo {name}."

    # Não conhecido - tenta abrir como site direto, senão busca no Google.
    if "." in name and " " not in name:
        webbrowser.open(f"https://{name}")
        return f"Abrindo {name}."

    webbrowser.open(f"https://www.google.com/search?q={quote(name)}")
    return f"Não reconheci {name}, então pesquisei no Google."


def search_youtube(query):
    """Busca o termo pedido no YouTube (via yt-dlp, sem precisar de chave de
    API) e abre direto o primeiro vídeo encontrado. Se a busca falhar por
    qualquer motivo (sem internet, yt-dlp desatualizado por uma mudança no
    site, etc.), cai de volta para abrir a página de busca do YouTube, que
    sempre funciona. Retorna uma frase descrevendo o que fez.
    """
    try:
        import yt_dlp

        options = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": True,
            "socket_timeout": 8,
        }
        with yt_dlp.YoutubeDL(options) as downloader:
            info = downloader.extract_info(f"ytsearch1:{query}", download=False)
        entries = info.get("entries") or []
        if entries and entries[0].get("id"):
            video_id = entries[0]["id"]
            title = entries[0].get("title") or query
            webbrowser.open(f"https://www.youtube.com/watch?v={video_id}")
            return f'Abrindo "{title}" no YouTube.'
    except Exception as error:
        print("Busca direta no YouTube via yt-dlp falhou, caindo para a busca padrão:", error)

    webbrowser.open(f"https://www.youtube.com/results?search_query={quote(query)}")
    return f'Buscando "{query}" no YouTube.'


def open_documentation(topic):
    """Abre uma busca por documentação oficial no navegador padrão."""
    topic = topic.strip()
    if not topic:
        return "Qual documentação você quer abrir?"

    documentation_url = _DOCUMENTATION_URLS.get(normalize_text(topic))
    if documentation_url:
        webbrowser.open(documentation_url, new=2)
        return f"Abrindo a documentação oficial de {topic}."

    query = quote(f"documentação oficial {topic}")
    webbrowser.open(f"https://www.google.com/search?q={query}", new=2)
    return f"Abrindo uma busca pela documentação oficial de {topic}."


def open_work_mode(name):
    """Abre, de uma vez, todos os sites/apps configurados para o "modo"
    pedido (ver config.WORK_MODES) - cada item passa por open_target(), a
    mesma lógica usada pra "abra o youtube" etc. Retorna uma frase
    descrevendo o que fez.
    """
    targets = WORK_MODES.get(name)
    if not targets:
        if WORK_MODES:
            known = ", ".join(sorted(WORK_MODES))
            return f"Não tenho o modo \"{name}\" configurado. Os que conheço são: {known}."
        return "Ainda não tenho nenhum modo configurado."

    for target in targets:
        open_target(target)

    return f"Abrindo o modo {name}."


def take_screenshot():
    os.makedirs(SCREENSHOT_FOLDER, exist_ok=True)
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    path = os.path.join(SCREENSHOT_FOLDER, f"screenshot_{timestamp}.png")

    image = ImageGrab.grab()
    image.save(path)
    return path


def get_battery_status():
    battery = psutil.sensors_battery()
    if battery is None:
        return "Este dispositivo não informa bateria - provavelmente é um desktop."

    percent = round(battery.percent)
    if battery.power_plugged:
        return f"A bateria está em {percent} por cento e carregando."
    return f"A bateria está em {percent} por cento, sem carregar."
