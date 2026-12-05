import ctypes
import json
import math
import random
import socket
import threading
import time
import webbrowser
from ctypes import wintypes

import webview

WINDOW_TITLE = "Nico"
WINDOW_WIDTH = 500
WINDOW_HEIGHT = 420  # alto o bastante pra ler respostas longas no transcript
BACKGROUND_COLOR = "#05060a"
_window = None
_pet_window = None
_pet_listening = False
_pet_poke = False
_bubble_window = None
PET_TITLE = "Nico - robozinho"
PET_WIDTH = 120  # mínimo que o WinForms aceita; o robô fica centralizado
PET_HEIGHT = 80
PET_SPEED_PX = 2
PET_FRAME_SECONDS = 0.04
# Preenchido em open_desktop_window() - usado pelo botão "Memória" do HUD
# pra abrir a galáxia no navegador padrão, já que a janela compacta do HUD
# (sem bordas, 460x235, sempre no topo) não foi pensada pra mostrar um
# grafo grande - não dá pra "maximizar" essa janela, ela é assim de
# propósito, então a galáxia abre à parte, numa aba normal de navegador.
_memory_url = "http://127.0.0.1:5000/memory"


class _PetApi:
    def show_hud(self):
        show_desktop_window()

    def poke(self):
        global _pet_poke
        _pet_poke = True


class _WindowApi:
    def close_nico(self):
        # O botao "x" do HUD só esconde a janela - não encerra o processo.
        # Nico é um assistente que deve continuar ouvindo em segundo plano
        # mesmo com o HUD fechado; destruir a janela aqui encerraria
        # webview.start() e, com isso, o processo inteiro (voz, lembretes,
        # monitor de segurança) - exatamente o bug relatado pelo usuário
        # ("fechei a aba e ele parou de responder à chamada").
        if _window is not None:
            _window.hide()

    def open_memory(self):
        webbrowser.open(_memory_url)


def show_desktop_window():
    if _window is not None:
        _window.show()


def hide_desktop_window():
    if _window is not None:
        _window.hide()


def _work_area():
    """Área útil da tela (sem a barra de tarefas): left, top, right, bottom."""
    rect = wintypes.RECT()
    ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(rect), 0)  # SPI_GETWORKAREA
    return rect.left, rect.top, rect.right, rect.bottom


def set_pet_listening(listening):
    """Chamado pela voz: depois da wake word o robozinho para e "presta
    atenção" (é o aviso visual de que o Nico está ouvindo, já que o HUD
    agora só abre clicando nele)."""
    global _pet_listening
    _pet_listening = listening


def _hwnd(window):
    window.events.before_show.wait()
    return window.native.Handle.ToInt32()


def _hide_from_taskbar(hwnd):
    """Tira a janela da barra de tarefas (o ícone do Python que aparecia lá):
    vira "janela de ferramenta" em vez de "janela de app"."""
    user = ctypes.windll.user32
    ex_style = user.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
    user.SetWindowLongW(hwnd, -20, (ex_style | 0x80) & ~0x40000)  # +TOOLWINDOW -APPWINDOW
    if user.IsWindowVisible(hwnd):  # a barra só percebe a mudança num esconde/mostra
        user.ShowWindow(hwnd, 0)
        user.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE


# Partes do robô por pose, em pixels da janela (robô centrado em x=60,
# mesmas medidas de ui/web/pet.html). "ellipse"/"round"/"rect" -> tipo de região;
# "round" aceita um 6º valor com o arredondamento (padrão 36).
# shortcut: pixels fixos a 100% de escala do Windows; com 125%/150% o recorte
# precisa ser multiplicado pela escala.
_STAND = (
    ("round", 36, 20, 85, 61), ("ellipse", 54, 2, 67, 15), ("rect", 58, 8, 62, 21),
    ("round", 47, 60, 55, 74, 8), ("round", 65, 60, 73, 74, 8),
)
_SIT = (("round", 36, 34, 85, 75), ("ellipse", 54, 16, 67, 29), ("rect", 58, 22, 62, 35))
PET_POSES = {
    "walk": _STAND,
    "listen": _STAND,
    "air": _STAND,      # no ar: pulando, caindo ou sendo carregado pelo mouse
    "happy": _STAND,    # clique duplo: pula de alegria
    "dance": _STAND,    # dancinha: pulinhos virando de lado
    "look": _STAND,     # parado, olhando em volta
    "yawn": _STAND,     # bocejo ao acordar
    "sit": _SIT,
    "sleep": _SIT + (("round", 88, 6, 116, 26),),       # balãozinho "zZ"
    "play": _STAND + (("ellipse", 90, 61, 104, 75),),   # bolinha na frente
    # pesquisando: lupa na frente (lente + cabo)
    "search": _STAND + (("ellipse", 80, 34, 94, 48), ("rect", 85, 46, 89, 57)),
    # pensando/executando: digitando num notebook (tela + base)
    "think": _STAND + (("rect", 80, 52, 101, 67), ("rect", 76, 67, 105, 71)),
    # lendo documentos: livro aberto do lado
    "read": _STAND + (("rect", 79, 38, 101, 53),),
}
_STATUS_POSES = {"Pensando": "think", "Executando ação": "think", "Lendo documentos": "read"}
_NIGHT_HOURS = (23, 6)  # das 23h às 6h ele prefere dormir
# Quanto tempo (s) cada pose sorteada dura e com que peso é sorteada.
# "perch" = pular e andar em cima da janela que estiver em primeiro plano.
_POSE_DURATION = {"walk": (6, 15), "sit": (5, 10), "sleep": (10, 20), "play": (6, 12), "perch": (8, 15),
                  "dance": (4, 7), "look": (4, 8), "yawn": (2.4, 2.4)}
_POSE_WEIGHTS = {"walk": 5, "sit": 2, "sleep": 1, "play": 2, "perch": 2, "dance": 1, "look": 2}
PET_BOB_PX = 2           # andando, a janela sobe e desce: é o "passo"
PET_FEET_Y = 75          # onde os pés tocam o chão, dentro da janela de 80px
PET_GRAVITY = 1.0        # px/quadro²
PET_JUMP_FRAMES = 22     # duração de um pulo até o alvo
BUBBLE_WIDTH = 280
BUBBLE_HEIGHT = 100
# O balão mostra a frase que está sendo falada; se ela não couber, o texto
# desce devagar (~15 caracteres por segundo, o ritmo da voz).
_BUBBLE_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;background:#151729;overflow:hidden;user-select:none}
#b{box-sizing:border-box;height:100%;padding:8px 12px;border:2px solid #22e5ff;border-radius:12px}
#t{height:100%;overflow:hidden;color:#e6f6ff;font:13px/1.35 'Segoe UI',sans-serif}
</style></head><body><div id="b"><div id="t"></div></div>
<script>let timer;function setText(t){const el=document.getElementById('t');el.textContent=t;el.scrollTop=0;
clearInterval(timer);const max=el.scrollHeight-el.clientHeight;if(max<=0)return;
const step=max/(t.length/15*10);let pos=-step*10;timer=setInterval(()=>{pos+=step;el.scrollTop=Math.max(0,pos);
if(pos>=max)clearInterval(timer)},100)}</script></body></html>"""


def _apply_pet_shape(hwnd, pose, direction):
    """Recorta a janela no formato da pose atual. A transparência do
    pywebview não funciona com o WebView2 aqui, então sem isso sobraria
    um retângulo em volta dele. Virado pra esquerda, o recorte é espelhado."""
    gdi = ctypes.windll.gdi32
    makers = {"rect": gdi.CreateRectRgn, "ellipse": gdi.CreateEllipticRgn}
    region = gdi.CreateRectRgn(0, 0, 0, 0)
    for kind, x1, y1, x2, y2, *radius in PET_POSES[pose]:
        if direction < 0:
            x1, x2 = PET_WIDTH - x2, PET_WIDTH - x1
        if kind == "round":
            r = radius[0] if radius else 36
            part = gdi.CreateRoundRectRgn(x1, y1, x2, y2, r, r)
        else:
            part = makers[kind](x1, y1, x2, y2)
        gdi.CombineRgn(region, region, part, 2)  # RGN_OR
        gdi.DeleteObject(part)
    ctypes.windll.user32.SetWindowRgn(hwnd, region, True)  # o Windows passa a ser dono da região


def _prepare_pet_window(hwnd):
    # Sem isso o Windows 11 ainda desenha a moldura arredondada (um
    # retângulo escuro) em volta do recorte: política de NC desligada,
    # cantos sem arredondar, sem backdrop do sistema.
    off = ctypes.c_int(1)
    for attribute in (2, 33, 38):
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(off), 4)
    _hide_from_taskbar(hwnd)


def _window_rect(hwnd):
    rect = wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return rect


def _perch_target(own_hwnds, work_top):
    """Janela em primeiro plano onde dá pra subir: visível, não minimizada
    nem maximizada (o topo dela estaria fora da tela) e larga o bastante."""
    user = ctypes.windll.user32
    hwnd = user.GetForegroundWindow()
    if not hwnd or hwnd in own_hwnds or not user.IsWindowVisible(hwnd):
        return None
    if user.IsIconic(hwnd) or user.IsZoomed(hwnd):
        return None
    rect = _window_rect(hwnd)
    if rect.right - rect.left < PET_WIDTH + 60 or rect.top - PET_FEET_Y < work_top + 10:
        return None
    return hwnd


def _mouse_holding(hwnd):
    """Botão esquerdo apertado com o cursor em cima do robozinho."""
    user = ctypes.windll.user32
    if not user.GetAsyncKeyState(0x01) & 0x8000:  # VK_LBUTTON
        return False
    point = wintypes.POINT()
    user.GetCursorPos(ctypes.byref(point))
    rect = _window_rect(hwnd)
    return rect.left <= point.x < rect.right and rect.top <= point.y < rect.bottom


def _pet_loop():
    """Anda, senta, dorme, brinca de bola e sobe na janela aberta, logo
    acima da barra de tarefas. Microfone pausado -> dorme; depois da wake
    word -> para e escuta; dá pra arrastar com o mouse (cai ao soltar);
    clique duplo -> pula de alegria. Também mostra o balão de fala."""
    from core import state  # import local: state não depende da janela

    user = ctypes.windll.user32
    hwnd = _hwnd(_pet_window)
    _prepare_pet_window(hwnd)
    hud_hwnd = _hwnd(_window)
    _hide_from_taskbar(hud_hwnd)
    bubble_hwnd = _hwnd(_bubble_window)
    _hide_from_taskbar(bubble_hwnd)
    own = {hwnd, hud_hwnd, bubble_hwnd}

    left, top, right, bottom = _work_area()
    floor_y = bottom - PET_HEIGHT
    x, y, vx, vy, direction = float(left), float(floor_y), 0.0, 0.0, 1
    airborne = False
    land_y = floor_y          # onde o pulo/queda atual termina
    perch = None              # hwnd da janela onde ele está em cima
    pose, shown = "walk", None
    until = time.time() + random.uniform(*_POSE_DURATION["walk"])
    bubble_text = ""
    frame = 0
    global _pet_poke

    while True:
        try:
            # --- carregado pelo mouse (easy_drag do pywebview move a janela)
            if _mouse_holding(hwnd):
                rect = _window_rect(hwnd)
                x, y, vx, vy, perch = float(rect.left), float(rect.top), 0.0, 0.0, None
                airborne, land_y = y < floor_y, floor_y
                pose = "air"
            # --- no ar: pulando ou caindo
            elif airborne:
                x += vx
                vy += PET_GRAVITY
                y += vy
                if vx:
                    direction = 1 if vx > 0 else -1
                if vy > 0 and y >= land_y:
                    y, vx, vy, airborne = float(land_y), 0.0, 0.0, False
                x = max(left, min(x, right - PET_WIDTH))
                _pet_window.move(int(x), int(y))
            else:
                if pose in ("air", "happy"):  # acabou de pousar ou de ser solto
                    pose = "perch" if perch else "walk"
                    until = time.time() + random.uniform(*_POSE_DURATION[pose])
                if _pet_poke:  # clique duplo
                    _pet_poke = False
                    pose, vy, airborne, land_y = "happy", -11.0, True, int(y)
                elif state.get_status() == "Pesquisando":
                    pose = "search"
                elif state.get_status() in _STATUS_POSES and state.get_status_age() < 30:
                    pose = _STATUS_POSES[state.get_status()]
                elif _pet_listening:
                    pose = "listen"
                elif state.in_focus():
                    pose = "think"  # modo foco: trabalhando no notebook
                elif not state.is_mic_enabled():
                    pose, until = "sleep", 0  # ao religar o microfone ele boceja
                elif pose == "dance":  # pulinhos virando de lado até o tempo acabar
                    if time.time() >= until:
                        pose = "walk"
                    else:
                        vy, airborne, land_y, direction = -5.0, True, int(y), -direction
                elif pose == "sleep" and time.time() >= until:
                    pose = "yawn"
                    until = time.time() + random.uniform(*_POSE_DURATION["yawn"])
                elif pose in ("listen", "search", "think", "read") or time.time() >= until:
                    if perch:  # acabou o passeio em cima da janela: pula pro chão
                        perch, airborne, land_y, vy = None, True, floor_y, -4.0
                        vx = 2.0 * direction
                        pose = "air"
                    else:
                        weights = dict(_POSE_WEIGHTS)
                        hour = time.localtime().tm_hour
                        if hour >= _NIGHT_HOURS[0] or hour < _NIGHT_HOURS[1]:
                            weights["sleep"] = 12  # de madrugada quase sempre cochilando
                        pose = random.choices(list(weights), weights=weights.values())[0]
                        until = time.time() + random.uniform(*_POSE_DURATION[pose])
                        if pose == "perch":
                            target = _perch_target(own, top)
                            if target:
                                rect = _window_rect(target)
                                tx = max(rect.left, min(x, rect.right - PET_WIDTH))
                                ty = rect.top - PET_FEET_Y
                                # quadros suficientes pra chegar no alvo já descendo
                                n = max(PET_JUMP_FRAMES, int(math.sqrt(2 * abs(ty - y) / PET_GRAVITY)) + 2)
                                vx = (tx - x) / n
                                vy = (ty - y) / n - PET_GRAVITY * (n + 1) / 2
                                perch, airborne, land_y, pose = target, True, ty, "air"
                            else:
                                pose = "walk"

                # Em cima de uma janela: se ela sumir, minimizar ou mudar
                # de lugar, o robozinho cai.
                walk_left, walk_right = left, right
                if perch and not airborne:
                    rect = _window_rect(perch)
                    if (not user.IsWindow(perch) or not user.IsWindowVisible(perch)
                            or user.IsIconic(perch) or rect.top - PET_FEET_Y != int(y)
                            or not rect.left - 30 <= x <= rect.right - PET_WIDTH + 30):
                        perch, airborne, land_y, vy, pose = None, True, floor_y, 0.0, "air"
                    else:
                        walk_left, walk_right = rect.left, rect.right

                if not airborne and pose in ("walk", "play", "perch"):
                    x += PET_SPEED_PX * direction
                    if x <= walk_left or x >= walk_right - PET_WIDTH:
                        direction = -direction
                        x = max(walk_left, min(x, walk_right - PET_WIDTH))
                    frame += 1
                    bob = PET_BOB_PX if frame // 5 % 2 else 0
                    _pet_window.move(int(x), int(y) - bob)

            css_pose = "walk" if pose == "perch" else pose
            if (css_pose, direction) != shown:
                if not airborne:
                    _pet_window.move(int(x), int(y))  # desfaz o sobe-desce do passo
                _pet_window.evaluate_js(f"setPose('{css_pose}', {direction})")
                _apply_pet_shape(hwnd, css_pose, direction)
                shown = (css_pose, direction)

            # --- balão de fala (texto vem de tts.speak via state.set_bubble)
            text = state.get_bubble()
            if text != bubble_text:
                bubble_text = text
                if text:
                    _bubble_window.evaluate_js(f"setText({json.dumps(text)})")
                    user.ShowWindow(bubble_hwnd, 4)  # SW_SHOWNOACTIVATE: não rouba o foco
                else:
                    user.ShowWindow(bubble_hwnd, 0)
            if bubble_text:
                bx = max(left, min(int(x) + PET_WIDTH // 2 - BUBBLE_WIDTH // 2, right - BUBBLE_WIDTH))
                by = max(top, int(y) - BUBBLE_HEIGHT + 4)
                _bubble_window.move(bx, by)
        except Exception as error:  # um erro de janela não pode matar o robozinho
            print("Pet loop error:", error)
            time.sleep(1)
        time.sleep(PET_FRAME_SECONDS)


def _start_pet_and(on_ready):
    def start():
        threading.Thread(target=_pet_loop, daemon=True).start()
        if on_ready:
            on_ready()
    return start


def _wait_for_server(host, port, timeout=10):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.2)
    return False


def open_desktop_window(url, host="127.0.0.1", port=5000, hidden=False, on_ready=None):
    global _window, _pet_window, _bubble_window, _memory_url
    _memory_url = f"http://{host}:{port}/memory"
    _wait_for_server(host, port)
    screen = webview.screens[0]
    x = max(0, (screen.width - WINDOW_WIDTH) // 2)
    _window = webview.create_window(
        WINDOW_TITLE,
        url,
        width=WINDOW_WIDTH,
        height=WINDOW_HEIGHT,
        x=x,
        y=12,
        background_color=BACKGROUND_COLOR,
        min_size=(460, 210),
        hidden=hidden,
        frameless=True,
        on_top=True,
        easy_drag=True,
        js_api=_WindowApi(),
    )
    _, _, _, bottom = _work_area()
    _pet_window = webview.create_window(
        PET_TITLE,
        f"http://{host}:{port}/pet",
        width=PET_WIDTH,
        height=PET_HEIGHT,
        x=0,
        y=bottom - PET_HEIGHT,
        frameless=True,
        on_top=True,
        min_size=(PET_WIDTH, PET_HEIGHT),
        background_color=BACKGROUND_COLOR,
        easy_drag=True,  # dá pra carregar o robozinho com o mouse
        resizable=False,
        js_api=_PetApi(),
    )
    _bubble_window = webview.create_window(
        "Nico - balão",
        html=_BUBBLE_HTML,
        width=BUBBLE_WIDTH,
        height=BUBBLE_HEIGHT,
        hidden=True,
        frameless=True,
        on_top=True,
        focus=False,
        resizable=False,
        min_size=(BUBBLE_WIDTH, BUBBLE_HEIGHT),
        background_color="#151729",
    )
    webview.start(func=_start_pet_and(on_ready))
