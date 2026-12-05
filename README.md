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

## Estrutura de pastas

```text
Nico/
├── nico.py                 # ponto de entrada: liga tudo (voz, painel, lembretes, robozinho)
├── core/                   # base usada por todo o resto
│   ├── config.py           #   todas as configurações e gatilhos de comando (lê o .env)
│   ├── state.py            #   estado compartilhado entre threads (status, histórico, mic)
│   ├── database.py         #   SQLite: conversas, fatos, lembretes e backup automático
│   ├── crypto_utils.py     #   criptografia dos dados pessoais (Fernet + DPAPI)
│   ├── text_utils.py       #   normalização de texto, tokens, pedidos "educados"
│   └── personality.py      #   personalidade do Nico (prompt do sistema)
├── brain/                  # entender o pedido e montar a resposta
│   ├── commands.py         #   roteador central: classifica e executa cada comando
│   ├── llm.py              #   modelo local (Ollama)
│   ├── cloud_llm.py        #   IA em nuvem: Groq -> Gemini -> Kimi
│   ├── memory.py           #   busca na memória de conversas (similaridade)
│   ├── facts.py            #   fatos que a usuária pediu para lembrar
│   ├── documents.py        #   leitura das pastas de pesquisa/anotações do Drive
│   ├── web_search.py       #   busca na web (Tavily)
│   ├── research.py         #   "Modo Pesquisa": relatório em PDF com referências
│   ├── code_builder.py     #   geração de projetos e "modo réplica" (pasta isolada)
│   └── calculator.py       #   calculadora falada, sem eval()
├── audio/                  # ouvir e falar
│   ├── voice.py            #   loop de voz: ativação -> ouvir -> responder
│   ├── wake_word.py        #   detecção local de "Nico" e de duas palmas (Vosk)
│   ├── speech_to_text.py   #   transcrição (Groq Whisper, Whisper local)
│   ├── speaker_id.py       #   reconhecimento da voz da usuária
│   └── tts.py              #   fala (edge-tts, com voz local de reserva)
├── integrations/           # ações no computador e serviços externos
│   ├── system_control.py   #   abrir apps/sites, volume, música, print, janelas
│   ├── reminders.py        #   lembretes, timers, agenda e foco
│   ├── weather.py          #   clima e previsão (Open-Meteo)
│   ├── google_calendar.py  #   agenda do Google (link iCal, só leitura)
│   ├── google_account.py   #   Gmail (só leitura) e criação de eventos (OAuth)
│   └── security_monitor.py #   estado do Norton e do Firewall
├── ui/                     # o que aparece na tela
│   ├── web_server.py       #   servidor Flask local (HUD, galáxia, API)
│   ├── desktop_app.py      #   janelas pywebview: HUD, robozinho e balão de fala
│   └── web/                #   HTML/CSS/JS: HUD, galáxia de memória, robozinho
├── docs/                   # documentação para leitura
│   ├── COMANDOS_NICO.txt   #   comandos do PowerShell para rodar e manter o Nico
│   └── Nico_Documentacao.txt # documentação completa do projeto
├── scripts/                # utilitários avulsos (ex.: make_icon.py gera o ícone)
├── AGENTS.md               # arquitetura detalhada e histórico de decisões
├── requirements.txt        # dependências Python
├── .env.example            # modelo das chaves de API (o .env real fica fora do repositório)
├── Iniciar Nico.bat        # atalho para iniciar o Nico
└── nico_icon.ico           # ícone do atalho
```

Pastas criadas durante o uso (`tts_cache/`, `screenshots/`, `projetos_gerados/`, `pesquisas/`,
`anotacoes/`) e o banco `nico_memory.db` ficam na raiz e não vão para o Git.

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
[`docs/COMANDOS_NICO.txt`](docs/COMANDOS_NICO.txt) para o passo a passo.

```powershell
py -3.11 -m pip install -r requirements.txt
py -3.11 nico.py
```

## Licença

Todos os direitos reservados - veja [`LICENSE`](LICENSE). O código é disponibilizado apenas para
leitura/avaliação (ex.: portfólio, recrutamento); uso, cópia, modificação ou redistribuição não
são permitidos sem autorização.
