import datetime

import requests

from core.config import (
    CONTEXT_HISTORY_LIMIT,
    OLLAMA_KEEP_ALIVE,
    OLLAMA_MODEL,
    OLLAMA_NUM_PREDICT,
    OLLAMA_TEMPERATURE,
    OLLAMA_TIMEOUT,
    OLLAMA_URL,
)
from core.personality import NICO_PERSONALITY_PROMPT


def build_context_prompt(command_text, conversation_history):
    if not conversation_history:
        return command_text

    recent = conversation_history[-CONTEXT_HISTORY_LIMIT:]
    context = "\n".join(
        f"Usuário: {user}\nNico: {assistant}"
        for user, assistant in recent
    )
    return f"{context}\nUsuário: {command_text}\nNico:"


def ask_ollama(prompt):
    response = requests.post(
        OLLAMA_URL,
        json={
            "model": OLLAMA_MODEL,
            "prompt": (
                f"{NICO_PERSONALITY_PROMPT}\n\n"
                "Regras de resposta: se a pergunta for específica, responda com "
                "foco em critérios, exclusões, contexto e restrições do pedido; "
                "não generalize, não fale de forma ampla demais e não assuma "
                "o que a pessoa não pediu. Se faltar dado importante, peça o "
                "mínimo necessário antes de responder. Responda em no máximo "
                "4 frases curtas, porque a resposta será falada em voz alta.\n\n"
                "Se o usuário perguntar a hora atual, responda exatamente [TIME]. "
                "Se o usuário disser olá ou perguntar como você está, responda "
                "educadamente e de forma breve. "
                "Exemplos:\n"
                "Usuário: olá\n"
                "Nico: Olá! Em que posso ajudar hoje?\n"
                "Usuário: como você está\n"
                "Nico: Estou bem, obrigado por perguntar. Como posso ajudar?\n"
                "Usuário: que horas são\n"
                "Nico: [TIME]\n"
                f"Usuário: {prompt}\n"
                "Nico:"
            ),
            "stream": False,
            "keep_alive": OLLAMA_KEEP_ALIVE,
            "options": {
                "temperature": OLLAMA_TEMPERATURE,
                "num_predict": OLLAMA_NUM_PREDICT,
            }
        },
        timeout=OLLAMA_TIMEOUT,
    )
    response.raise_for_status()
    data = response.json()
    return clean_answer(data["response"], cut_off=data.get("done_reason") == "length")


def clean_answer(text, cut_off=False):
    """Tira o rótulo "Nico:" que o modelo às vezes repete e, se a geração
    bateu no limite de tokens, descarta a frase cortada no meio."""
    text = text.strip()
    while text.lower().startswith("nico:"):
        text = text[5:].strip()
    if cut_off:
        end = max(text.rfind(p) for p in ".!?")
        if end > 0:
            text = text[: end + 1]
    return text


assert clean_answer("Nico: Oi. Tudo bem? Ambas têm suas próp", cut_off=True) == "Oi. Tudo bem?"
assert clean_answer("Nico: Nico: Oi") == "Oi"


def get_current_time():
    current_time = datetime.datetime.now()
    return current_time.strftime("%H:%M")
