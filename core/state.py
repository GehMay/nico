import threading
import time

# Histórico de conversas da sessão atual (RAM), compartilhado entre a GUI,
# o loop de voz e o servidor web.
conversation_history = []

_lock = threading.Lock()
_status = "Nico está iniciando..."
_status_since = time.time()

# Botão de "pausar o microfone" no HUD - pra testar o Nico em lugar público
# sem ele ficar ouvindo o ambiente. Começa ligado (True = escutando normal).
_mic_enabled = True
_pending_research = None
_bubble = ("", 0.0)  # (texto, até quando mostrar - time.time())
_pending_document_update = None
_pending_delete = None  # {"kind": "reminder"|"fact", "id": ..., "text": ...}


def get_status():
    with _lock:
        return _status


def set_status(message):
    global _status, _status_since
    with _lock:
        if message != _status:
            _status_since = time.time()
        _status = message


def get_status_age():
    """Há quantos segundos o status atual começou ("Pensando" pode ficar
    parado depois de um comando digitado - o robozinho usa isso)."""
    with _lock:
        return time.time() - _status_since


def is_mic_enabled():
    with _lock:
        return _mic_enabled


def set_mic_enabled(enabled):
    global _mic_enabled
    with _lock:
        _mic_enabled = enabled


def get_pending_research():
    with _lock:
        return dict(_pending_research) if _pending_research else None


def set_pending_research(request):
    global _pending_research
    with _lock:
        _pending_research = dict(request) if request else None


def get_pending_document_update():
    with _lock:
        return dict(_pending_document_update) if _pending_document_update else None


def set_pending_document_update(request):
    global _pending_document_update
    with _lock:
        _pending_document_update = dict(request) if request else None


def set_bubble(text, seconds):
    """Texto pro balãozinho em cima do robozinho (desktop_app lê daqui)."""
    global _bubble
    with _lock:
        _bubble = (text, time.time() + seconds)


def get_bubble():
    with _lock:
        text, until = _bubble
    return text if time.time() < until else ""


def get_pending_delete():
    with _lock:
        return dict(_pending_delete) if _pending_delete else None


def set_pending_delete(request):
    global _pending_delete
    with _lock:
        _pending_delete = dict(request) if request else None


_focus_until = 0.0


def set_focus_until(timestamp):
    """Até quando (time.time()) o modo foco vai - 0 desliga."""
    global _focus_until
    with _lock:
        _focus_until = timestamp


def in_focus():
    with _lock:
        return time.time() < _focus_until
