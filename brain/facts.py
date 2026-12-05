from core.database import fetch_all_facts
from brain.memory import keyword_score
from core.text_utils import tokenize


def search_facts(query_text, max_results=5):
    """Procura fatos salvos pelo usuário (via 'remember ...') relevantes
    para a pergunta atual. Retorna uma lista de (score, fact_text).
    """
    query_tokens = tokenize(query_text)
    if not query_tokens:
        return []

    # Palavras curtas ("me", "e", "de", "as") aparecem em quase tudo e faziam
    # qualquer pergunta "bater" com qualquer fato - exige uma palavra de verdade.
    query_words = {token for token in query_tokens if len(token) >= 4}
    matches = []
    for _fact_id, fact_text, _created_at in fetch_all_facts():
        fact_tokens = tokenize(fact_text)
        if not query_words & set(fact_tokens):
            continue
        score = keyword_score(query_tokens, fact_tokens)
        if score > 0:
            matches.append((score, fact_text))

    matches.sort(key=lambda item: item[0], reverse=True)
    return matches[:max_results]


def build_facts_prompt(command_text, matches):
    facts_list = "\n".join(f"- {fact_text}" for _, fact_text in matches)
    return (
        "O usuário pediu anteriormente para você lembrar dos fatos abaixo. "
        "Use-os para responder à pergunta, se forem relevantes. Responda em "
        "português do Brasil, em até três frases, de forma natural para "
        "fala.\n\n"
        f"Fatos lembrados:\n{facts_list}\n\n"
        f"Pergunta: {command_text}\n"
        "Resposta:"
    )
