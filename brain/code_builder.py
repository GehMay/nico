"""Geração de código via Kimi ("crie um site/projeto sobre X").

Decisão de segurança deliberada: os arquivos gerados são sempre escritos
numa pasta separada (`config.PROJECTS_FOLDER`), nunca nos arquivos reais do
Nico, e nunca são executados automaticamente - nem aqui, nem em nenhum
outro lugar deste projeto. Uma "sugestão de melhoria pro próprio Nico" usa
exatamente o mesmo caminho: vira um rascunho nessa pasta, pronto pra
revisão humana (e, se for pra entrar de verdade no Nico, uma conversa
normal pedindo pro Claude revisar e aplicar) - não um ciclo de
autoprogramação sem revisão. Ver "Follow-up round 33" no AGENTS.md para o
raciocínio completo por trás dessa decisão.
"""
import datetime
import os
import re
import time

import requests

from brain.cloud_llm import ask_cloud_fallback, ask_gemini, ask_groq, ask_kimi
from brain.web_search import search_web
from core.config import (
    CODE_GEN_TIMEOUT,
    GROQ_TOKENS_PER_MINUTE,
    MAX_PROJECT_FILE_BYTES,
    MAX_PROJECT_FILES,
    PROJECTS_FOLDER,
)

CODE_SYSTEM_PROMPT = (
    "Você é um gerador de código. Gere um projeto pequeno, completo e "
    "funcional a partir do pedido do usuário. Não invente requisitos que "
    "não foram pedidos, e não deixe partes incompletas ou com placeholders "
    "do tipo 'implemente aqui'.\n\n"
    "Responda SOMENTE com os arquivos do projeto, cada um exatamente neste "
    "formato, sem nenhum texto fora disso:\n\n"
    "### ARQUIVO: caminho/do/arquivo.ext\n"
    "```\n"
    "conteúdo completo do arquivo\n"
    "```\n\n"
    "Pode repetir esse bloco para cada arquivo (ex.: index.html, style.css, "
    "script.js, README.md). Caminhos de arquivo devem ser relativos, sem "
    "'..' e sem letra de unidade - tudo dentro de uma única pasta do "
    "projeto. Não use markdown fora dos blocos de código."
)

_FILE_BLOCK_RE = re.compile(
    r"###\s*ARQUIVO:\s*(?P<path>[^\n]+)\n```[a-zA-Z0-9_+-]*\n(?P<content>.*?)```",
    re.DOTALL,
)


def _safe_filename_slug(text, max_length=40):
    cleaned = "".join(char for char in text if char.isalnum() or char in " -_").strip()
    cleaned = "-".join(cleaned.split())
    return cleaned[:max_length] or "projeto"


def _is_safe_relative_path(path):
    path = path.strip().replace("\\", "/")
    if not path or path.startswith("/") or ".." in path.split("/"):
        return False
    if re.match(r"^[a-zA-Z]:", path):  # letra de unidade do Windows (ex.: C:)
        return False
    return True


def _parse_files(response_text):
    files = {}
    for match in _FILE_BLOCK_RE.finditer(response_text):
        path = match.group("path").strip()
        content = match.group("content")
        if not _is_safe_relative_path(path):
            print(f"Ignorando caminho de arquivo inseguro sugerido pelo modelo: {path!r}")
            continue
        if len(content.encode("utf-8")) > MAX_PROJECT_FILE_BYTES:
            print(f"Ignorando arquivo grande demais: {path!r}")
            continue
        files[path] = content
        if len(files) >= MAX_PROJECT_FILES:
            break
    return files


def _generate_code(prompt):
    """Kimi primeiro (o preferido pra código); se falhar (sem chave, sem
    saldo, fora do ar), Groq com orçamento de tokens; por último Gemini."""
    try:
        return ask_kimi(prompt, system_prompt=CODE_SYSTEM_PROMPT, timeout=CODE_GEN_TIMEOUT)
    except Exception as error:
        print("Kimi failed, trying Groq for code:", error)

    # O Groq gratuito aceita ~8000 tokens/minuto contando pergunta + resposta
    # máxima; sem limitar a resposta, ele recusa (429) na hora.
    # shortcut: estimativa de 3 caracteres por token; com tokenizer real daria pra apertar mais.
    max_tokens = max(2000, GROQ_TOKENS_PER_MINUTE - 400 - len(CODE_SYSTEM_PROMPT + prompt) // 3)
    for attempt in range(2):
        try:
            return ask_groq(
                prompt, system_prompt=CODE_SYSTEM_PROMPT, timeout=CODE_GEN_TIMEOUT, max_tokens=max_tokens
            )
        except requests.HTTPError as error:
            print("Groq code generation failed:", error)
            if attempt or error.response is None or error.response.status_code != 429:
                break
            time.sleep(60)  # cota do minuto estourada (ex.: pela etapa de pesquisa) - espera renovar
        except Exception as error:
            print("Groq code generation failed:", error)
            break

    return ask_gemini(prompt, system_prompt=CODE_SYSTEM_PROMPT, timeout=CODE_GEN_TIMEOUT)


def build_project(description, name=None):
    """Gera um projeto a partir da descrição pedida e salva em uma subpasta
    nova e isolada dentro de `config.PROJECTS_FOLDER`. Nunca executa nada.
    Devolve o caminho da pasta criada.

    Levanta RuntimeError se o Kimi não estiver configurado, se a chamada
    falhar, ou se a resposta não contiver nenhum arquivo reconhecível.
    """
    prompt = f"Pedido do usuário: {description}"
    files = _parse_files(_generate_code(prompt))
    if not files:
        raise RuntimeError("O modelo não devolveu nenhum arquivo reconhecível.")

    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    project_dir = os.path.join(PROJECTS_FOLDER, f"{timestamp}_{_safe_filename_slug(name or description)}")
    os.makedirs(project_dir, exist_ok=True)

    for relative_path, content in files.items():
        full_path = os.path.join(project_dir, relative_path)
        os.makedirs(os.path.dirname(full_path) or project_dir, exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as handle:
            handle.write(content)

    return project_dir


RECON_SYSTEM_PROMPT = (
    "Você analisa aplicativos a partir de informações públicas e escreve um "
    "mapa de reconhecimento em português do Brasil, em Markdown simples. "
    "Baseie-se somente nas fontes fornecidas; quando algo for dedução, "
    "marque com (inferido). Descreva funções e fluxos com suas próprias "
    "palavras - não copie textos, slogans nem nomes de marca do app."
)


def _build_recon_prompt(app_name, results):
    snippets = "\n".join(
        f"[{index}] {result.get('title', '')} ({result.get('url', '')}): "
        f"{result.get('content', '')[:1000]}"
        for index, result in enumerate(results, start=1)
    )
    return (
        f"Monte o mapa de reconhecimento do app \"{app_name}\" com estas seções:\n"
        "1. Resumo (o que o app faz e para quem)\n"
        "2. Telas (lista numerada S01, S02... com o que cada uma mostra)\n"
        "3. Fluxos principais do usuário (passo a passo)\n"
        "4. Funcionalidades, cada uma marcada como DEVE, DEVERIA ou PODERIA ter\n"
        "5. Modelo de dados provável (entidades e campos)\n"
        "6. Fontes (os números [n] usados)\n"
        "Seja direto: no máximo 600 palavras no total.\n\n"
        f"Fontes públicas:\n{snippets}"
    )


def replicate_app(app_name):
    """Versão simplificada do fluxo replica-*: pesquisa o app na web,
    escreve um mapa de telas/fluxos/funcionalidades e pede ao Kimi um
    projeto ORIGINAL inspirado nesse mapa (nome, visual e textos novos,
    dados de exemplo). Salva o mapa como MAPA_RECON.md junto do projeto, na
    mesma pasta isolada de build_project. Nunca executa nada.
    Devolve o caminho da pasta criada; levanta RuntimeError em falha.
    """
    queries = (
        f"{app_name} app funcionalidades",
        f"{app_name} como funciona telas tutorial",
        f"{app_name} review features",
    )
    results, seen = [], set()
    for query in queries:
        for result in search_web(query, max_results=4):
            url = (result or {}).get("url")
            if url and url not in seen:
                seen.add(url)
                results.append(result)
    if not results:
        raise RuntimeError(f"a busca não encontrou nada sobre '{app_name}'")

    recon_map = ask_cloud_fallback(
        _build_recon_prompt(app_name, results), system_prompt=RECON_SYSTEM_PROMPT
    )
    description = (
        f"Crie um app web ORIGINAL inspirado nas funcionalidades do mapa abaixo "
        f"(referência: {app_name}). Regras: invente um nome e uma identidade "
        "visual próprios; não use o nome, logo, ícones, cores de marca nem "
        "textos do app original; use dados de exemplo (sem backend real). "
        "Implemente primeiro o fluxo principal completo, depois as funcionalidades "
        "marcadas como DEVE. Inclua um README.md explicando como abrir e o "
        "que ficou de fora.\n\nMapa de reconhecimento:\n" + recon_map
    )
    project_dir = build_project(description, name=f"replica-{app_name}")
    with open(os.path.join(project_dir, "MAPA_RECON.md"), "w", encoding="utf-8") as handle:
        handle.write(recon_map)
    return project_dir

