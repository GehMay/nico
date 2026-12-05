# Nico

> **Projeto pessoal de portfólio - todos os direitos reservados.** Este repositório está público
> apenas para leitura e avaliação (recrutadores, professores, colegas). **Não são aceitos Pull
> Requests, forks com intenção de reuso, nem qualquer uso, cópia ou redistribuição do código sem
> autorização por escrito da autora** - veja [`LICENSE`](LICENSE).

Assistente de voz local, em português, para Windows - um projeto pessoal/acadêmico de portfólio.

Nico escuta por palavra-chave ("Nico") ou duas palmas, entende comandos falados ou digitados e
responde com IA em nuvem (Groq, com Gemini e Kimi de reserva), usando o Ollama local quando não há
internet. Tem memória persistente de conversas, fatos e lembretes, um robozinho animado que vive
na parte de baixo da tela, uma janela HUD compacta (pywebview) e um painel web (Flask) com galáxia
de memória, transcript e controles.

## Principais recursos

- Ativação local por voz (Vosk) ou duas palmas, sem depender da nuvem para ouvir o nome.
- Transcrição do comando via Groq Whisper (com dica de vocabulário técnico), com fallback para
  Whisper local (`faster-whisper`) e Google Speech Recognition.
- Respostas rápidas: fala em pedaços com pré-síntese, aviso curto ("Hum...") enquanto pensa, e a
  fala pode ser interrompida com duas palmas ou dizendo "Nico".
- Ferramentas (tool calling): pedidos ditos de jeitos variados ("liga o spotify", "tá muito
  alto") viram ações reais - abrir apps, volume, música, timer, YouTube, print.
- Robozinho de mesa: anda, senta, dorme, brinca, sobe em janelas, pode ser arrastado, mostra o
  que o Nico está fazendo (pesquisando, lendo, pensando) e um balão com a fala. Clicar nele abre
  o HUD.
- Memória com busca por similaridade (SQLite + Jaccard), fatos lembrados sob pedido e lembretes
  com hora marcada ou recorrentes ("toda segunda às 19h"). Lembretes e fatos podem ser listados e
  apagados por voz, sempre com confirmação. A galáxia de memória (`/memory`) deixa ver e apagar
  memórias individuais ou todas de uma vez.
- Agenda combinando lembretes próprios e Google Calendar; criação de eventos por voz e leitura de
  e-mails não lidos do Gmail (somente leitura, login OAuth da própria usuária).
- Clima e previsão, notícias do dia, calculadora, volume, música (teclas de mídia), janelas,
  anotações por voz, modo foco/pomodoro, abrir apps/sites, busca no YouTube, modos de trabalho.
- Resumir/traduzir o que foi copiado e descrever o que está na tela (apenas sob pedido).
- "Modo Pesquisa": busca na web e gera um relatório em PDF com referências.
- Geração de pequenos projetos de código via IA e "modo réplica" (mapeia um app público e gera
  uma versão original), sempre numa pasta isolada e nunca executada automaticamente - o projeto
  não se auto-modifica.
- Dados pessoais (conversas, fatos, lembretes, perfil de voz, token do Google) cifrados em
  repouso (AES/Fernet, chave protegida por DPAPI do Windows), com backup semanal automático
  também cifrado.

## Stack

Python 3.11, Flask, SQLite, Groq/Gemini/Kimi, Ollama, Vosk, Whisper (Groq e faster-whisper),
edge-tts, pywebview, vis-network, APIs do Google (OAuth).
Detalhes completos da arquitetura e do histórico de decisões estão em [`AGENTS.md`](AGENTS.md).

## Status

Projeto pessoal, considerado funcionalmente finalizado. O código está público para fins de
portfólio e avaliação técnica - não é um projeto open source ativo. Sinta-se à vontade para
explorar o código e abrir uma Issue com perguntas.

## Executando localmente

Requer Python 3.11 e (opcionais) Ollama local, chaves de API gratuitas para Groq, Gemini, Kimi e
Tavily, um link iCal do Google Calendar e um cliente OAuth do Google para Gmail/Agenda - veja [`.env.example`](.env.example) e
[`COMANDOS_NICO.txt`](COMANDOS_NICO.txt) para o passo a passo.

```powershell
py -3.11 -m pip install -r requirements.txt
py -3.11 nico.py
```

## Licença

Todos os direitos reservados - veja [`LICENSE`](LICENSE). O código é disponibilizado apenas para
leitura/avaliação (ex.: portfólio, recrutamento); uso, cópia, modificação ou redistribuição não
são permitidos sem autorização.
