import base64
import requests

from core.config import (
    CLOUD_TIMEOUT,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GROQ_API_KEY,
    GROQ_MODEL,
    KIMI_API_KEY,
    KIMI_MODEL,
)
from core.personality import NICO_PERSONALITY_PROMPT

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
KIMI_URL = "https://api.moonshot.ai/v1/chat/completions"

SYSTEM_PROMPT = (
    NICO_PERSONALITY_PROMPT
    + " Quando a pergunta for específica, priorize os critérios exatos do "
    "pedido, incluindo o que deve estar presente, o que deve ser evitado e "
    "qual nível de detalhe o usuário quer. Evite respostas genéricas, "
    "amplas ou vagas quando houver uma demanda precisa. Se faltarem dados "
    "cruciais, peça apenas o mínimo necessário antes de responder."
    + " Para respostas destinadas à fala, prefira poucas frases; desenvolva "
    "mais quando o usuário pedir detalhes ou quando a situação exigir clareza."
    " A resposta será lida em voz alta: não use tabelas, markdown, títulos, "
    "emojis nem blocos de código; escreva em texto corrido."
)


def ask_groq(prompt, system_prompt=SYSTEM_PROMPT, timeout=CLOUD_TIMEOUT, max_tokens=None, tools=None):
    """Com `tools`, devolve a mensagem inteira (pode trazer "tool_calls")
    em vez de só o texto."""
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not configured")

    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.4,
        # Pouco "raciocínio" interno: medido ~1,2s por resposta em vez de
        # ~1,6s, com a mesma qualidade, e sobra mais tokens pro conteúdo.
        "reasoning_effort": "low",
    }
    if max_tokens:
        payload["max_tokens"] = max_tokens
    if tools:
        payload["tools"] = tools
    response = requests.post(
        GROQ_URL,
        headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
        json=payload,
        timeout=timeout,
    )
    response.raise_for_status()
    message = response.json()["choices"][0]["message"]
    return message if tools else message["content"].strip()


def ask_gemini(prompt, system_prompt=SYSTEM_PROMPT, timeout=CLOUD_TIMEOUT):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    response = requests.post(
        GEMINI_URL,
        params={"key": GEMINI_API_KEY},
        json={
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4},
        },
        timeout=timeout,
    )
    response.raise_for_status()
    data = response.json()
    return data["candidates"][0]["content"]["parts"][0]["text"].strip()


def ask_gemini_vision(prompt, image_bytes, mime_type="image/jpeg", timeout=CLOUD_TIMEOUT):
    """Mesma chamada do ask_gemini, com uma imagem junto (ex.: print da tela)."""
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    response = requests.post(
        GEMINI_URL,
        params={"key": GEMINI_API_KEY},
        json={
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"parts": [
                {"inline_data": {"mime_type": mime_type, "data": base64.b64encode(image_bytes).decode()}},
                {"text": prompt},
            ]}],
            "generationConfig": {"temperature": 0.4},
        },
        timeout=timeout,
    )
    response.raise_for_status()
    data = response.json()
    return data["candidates"][0]["content"]["parts"][0]["text"].strip()


def ask_kimi(prompt, system_prompt=SYSTEM_PROMPT, timeout=CLOUD_TIMEOUT):
    if not KIMI_API_KEY:
        raise RuntimeError("KIMI_API_KEY is not configured")

    response = requests.post(
        KIMI_URL,
        headers={"Authorization": f"Bearer {KIMI_API_KEY}"},
        json={
            "model": KIMI_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.4,
        },
        timeout=timeout,
    )
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"].strip()


def ask_cloud_fallback(prompt, system_prompt=SYSTEM_PROMPT, timeout=CLOUD_TIMEOUT, skip_groq=False):
    """Tenta Groq, depois Gemini, depois Kimi, nessa ordem; se falhar (sem
    chave, cota estourada, erro de rede etc.) passa pro próximo. Se todos
    falharem, levanta a última exceção para quem chamou decidir o que fazer.

    `system_prompt` é opcional - por padrão usa a personalidade de voz
    curta do Nico, mas pode ser trocado (ex.: pelo "modo sério" de
    pesquisa, que precisa de respostas bem mais longas e escritas, não
    faladas).
    """
    errors = []

    for provider_name, ask_fn in (("Groq", ask_groq), ("Gemini", ask_gemini), ("Kimi", ask_kimi)):
        if skip_groq and ask_fn is ask_groq:
            continue  # quem chamou já tentou o Groq
        try:
            return ask_fn(prompt, system_prompt=system_prompt, timeout=timeout)
        except Exception as error:
            print(f"{provider_name} fallback failed:", error)
            errors.append(f"{provider_name}: {error}")

    raise RuntimeError("All cloud fallbacks failed - " + " | ".join(errors))
