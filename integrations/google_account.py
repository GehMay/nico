"""Gmail (só leitura) e criação de eventos no Google Agenda, com o login
OAuth da própria usuária (ver AGENTS.md, rodada 39, para configurar).

Credenciais do app: GOOGLE_CLIENT_ID + GOOGLE_CLIENT_SECRET no .env, ou o
arquivo google_client_secret.json em %LOCALAPPDATA%\\Nico. O token de acesso
fica criptografado (mesma chave DPAPI do banco) em %LOCALAPPDATA%\\Nico,
fora do OneDrive. Enviar e-mail fica de fora de propósito.
"""
import datetime
import json
import os
import threading
from email.utils import parseaddr

from core.config import (
    GOOGLE_CLIENT_FILE,
    GOOGLE_CLIENT_ID,
    GOOGLE_CLIENT_SECRET,
    GOOGLE_TOKEN_PATH,
    REMINDER_TIMEZONE,
)
from core.crypto_utils import decrypt_bytes, encrypt_bytes

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.events",
]
GMAIL_URL = "https://gmail.googleapis.com/gmail/v1/users/me"
CALENDAR_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
LOGIN_TIMEOUT_SECONDS = 180

_lock = threading.Lock()


def is_configured():
    return bool(GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET) or os.path.isfile(GOOGLE_CLIENT_FILE)


def _client_config():
    if GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET:
        return {"installed": {
            "client_id": GOOGLE_CLIENT_ID,
            "client_secret": GOOGLE_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost"],
        }}
    with open(GOOGLE_CLIENT_FILE, encoding="utf-8") as handle:
        return json.load(handle)


def _save_token(credentials):
    os.makedirs(os.path.dirname(GOOGLE_TOKEN_PATH), exist_ok=True)
    with open(GOOGLE_TOKEN_PATH, "wb") as handle:
        handle.write(encrypt_bytes(credentials.to_json().encode("utf-8")))


def _credentials():
    """Token salvo -> renova se venceu -> senão abre o navegador uma vez
    para a usuária autorizar (bloqueia até ela terminar, no máximo 3 min)."""
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    with _lock:
        credentials = None
        if os.path.isfile(GOOGLE_TOKEN_PATH):
            with open(GOOGLE_TOKEN_PATH, "rb") as handle:
                info = json.loads(decrypt_bytes(handle.read()))
            credentials = Credentials.from_authorized_user_info(info, SCOPES)
        if credentials and credentials.valid:
            return credentials
        if credentials and credentials.expired and credentials.refresh_token:
            try:
                credentials.refresh(Request())
                _save_token(credentials)
                return credentials
            except RefreshError:
                print("Google token refresh failed - asking for a new login.")

        flow = InstalledAppFlow.from_client_config(_client_config(), SCOPES)
        credentials = flow.run_local_server(
            port=0,
            timeout_seconds=LOGIN_TIMEOUT_SECONDS,
            authorization_prompt_message="",
            success_message="Pronto! Pode fechar esta aba e voltar para o Nico.",
        )
        if not credentials:
            raise RuntimeError("Login do Google não concluído")
        _save_token(credentials)
        return credentials


def _session():
    from google.auth.transport.requests import AuthorizedSession

    return AuthorizedSession(_credentials())


def get_unread_emails(limit=5):
    """Devolve (quantidade estimada, [(remetente, assunto), ...]) da caixa
    principal. Só lê remetente e assunto - nada do corpo do e-mail."""
    session = _session()
    response = session.get(
        f"{GMAIL_URL}/messages",
        params={"q": "is:unread in:inbox category:primary", "maxResults": limit},
        timeout=15,
    )
    response.raise_for_status()
    data = response.json()
    emails = []
    for message in data.get("messages", []):
        detail = session.get(
            f"{GMAIL_URL}/messages/{message['id']}",
            params={"format": "metadata", "metadataHeaders": ["From", "Subject"]},
            timeout=15,
        )
        detail.raise_for_status()
        headers = {h["name"].lower(): h["value"] for h in detail.json()["payload"].get("headers", [])}
        name, address = parseaddr(headers.get("from", ""))
        emails.append((name or address or "alguém", headers.get("subject", "(sem assunto)")))
    return data.get("resultSizeEstimate", len(emails)), emails


def create_event(title, start_utc, minutes=60):
    """Cria o evento na agenda principal. start_utc: datetime com fuso."""
    start_local = start_utc.astimezone()
    end_local = start_local + datetime.timedelta(minutes=minutes)
    response = _session().post(
        CALENDAR_URL,
        json={
            "summary": title,
            "start": {"dateTime": start_local.isoformat(), "timeZone": REMINDER_TIMEZONE},
            "end": {"dateTime": end_local.isoformat(), "timeZone": REMINDER_TIMEZONE},
        },
        timeout=15,
    )
    response.raise_for_status()
    return response.json()
