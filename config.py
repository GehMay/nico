import os

from dotenv import load_dotenv

# O .env fica em %LOCALAPPDATA%\Nico\.env, fora da pasta do projeto - essa
# pasta está dentro do OneDrive e sincroniza na nuvem, e o .env guarda
# chaves de API e o link secreto do Google Calendar. Mantém compatibilidade
# com instalações antigas: se não existir lá, cai de volta pro .env local
# (fora do Git, mas dentro da pasta sincronizada) até ser migrado.
_ENV_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Nico")
_EXTERNAL_ENV_PATH = os.path.join(_ENV_DIR, ".env")
if os.path.isfile(_EXTERNAL_ENV_PATH):
    load_dotenv(_EXTERNAL_ENV_PATH)
else:
    load_dotenv()  # fallback: .env local ao lado deste arquivo, se existir

# Comparados sem acento (text_utils.normalize_text agora remove acentos),
# por isso aqui ficam só formas sem acento.
WAKE_WORDS = ["nico", "nicolo", "nick", "nic"]
WAKE_WORD_ALIASES = {
    "niko": "nico",
    "nikko": "nico",
    "nicco": "nico",
    "nicko": "nico",
    "nicola": "nico",
    "nicol": "nico",
    "nicole": "nico",
    "nichole": "nico",
    "nikolai": "nico",
    "neeko": "nico",
    "niku": "nico",
}

# --- Ativação local por voz ou duas palmas (Vosk) --------------------------
WAKE_MODEL_PATH = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
    "Nico",
    "models",
    "vosk-model-small-pt-0.3",
)
WAKE_SAMPLE_RATE = 16000
WAKE_FRAME_LENGTH = 512
CLAP_MIN_PEAK = 8000
CLAP_MIN_RMS = 900
CLAP_MIN_ZERO_CROSSING_RATE = 0.12
CLAP_MIN_CREST_FACTOR = 4.0
CLAP_MIN_INTERVAL_SECONDS = 0.22
CLAP_MAX_INTERVAL_SECONDS = 1.3

# --- Reconhecimento de locutor (filtrar a voz do usuário de TV/vídeo) ------
# Mesmo modelo Vosk, agora o pacote de identificação de locutor (x-vector).
SPEAKER_MODEL_PATH = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
    "Nico",
    "models",
    "vosk-model-spk-0.4",
)
# Perfil de voz cadastrado (embedding cifrado) - fora da pasta do projeto
# (OneDrive), mesma lógica do .env e da chave de criptografia.
VOICE_PROFILE_PATH = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Nico", "voice_profile.json"
)
# Similaridade de cosseno mínima (0 a 1) para considerar "é a mesma pessoa".
# Testado com fala sintetizada: mesma voz ~0.81, vozes diferentes ~0.22 -
# 0.50 fica no meio, mas pode precisar de ajuste fino com a voz real do
# usuário e o microfone real (ruído de ambiente/qualidade do microfone
# mudam a distribuição real dos valores).
SPEAKER_SIMILARITY_THRESHOLD = 0.50
# Duração da gravação de cadastro - precisa de alguns segundos contínuos de
# fala pra extrair um x-vector confiável (testado: ~2s já funciona, frases
# de uma única palavra não dão sinal suficiente).
ENROLL_VOICE_DURATION_SECONDS = 12
ENROLL_VOICE_TRIGGERS = (
    "aprenda minha voz", "aprenda a minha voz", "cadastre minha voz",
    "cadastrar minha voz", "cadastre a minha voz", "memorize minha voz",
    "memorize a minha voz",
)

# --- Transcrição de comandos via Whisper local (faster-whisper) -----------
# Substitui a transcrição por nuvem (Google) depois da wake word: entende
# nomes/palavras em inglês misturados numa frase em português numa só
# passada (testado: "abra o spotify e toque minha playlist do youtube"
# saiu perfeito), sem precisar de duas chamadas como o fallback pt-BR/en-US.
# "base" é o equilíbrio testado entre velocidade (~2s por frase comum numa
# CPU comum) e qualidade - "small" é mais preciso e mais lento, "tiny" é
# mais rápido e perde precisão, principalmente em nomes.
WHISPER_MODEL_SIZE = "base"
WHISPER_LANGUAGE = "pt"
# Dica de vocabulário pro Whisper (Groq e local): sem ela, siglas e nomes
# técnicos viram palavras parecidas ("AZ-900" virava "AZ-96", "C900", "Z900").
# Acrescente aqui termos que você costuma falar e ele erra.
WHISPER_VOCABULARY_HINT = (
    "Conversa com o Nico sobre estudos e tecnologia: AZ-900, Microsoft Azure, "
    "Python, PHP, SQL, MariaDB, MySQL, PDO, DER, MER."
)
WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE_TYPE = "int8"

# Frequência da verificação local do serviço Norton e dos perfis do Firewall.
SECURITY_CHECK_INTERVAL_SECONDS = 300
SECURITY_STATUS_TRIGGERS = (
    "status de seguranca", "seguranca do meu pc", "meu antivirus esta ativo",
    "norton esta ativo", "firewall esta ativo",
)
OPEN_NORTON_TRIGGERS = ("abra o norton", "abra norton", "abrir o norton", "abrir norton")

# Quanto tempo de silêncio o SpeechRecognition espera antes de considerar que
# a pessoa terminou de falar (padrão da biblioteca: 0.8s - curto demais para
# uma pausa natural pra pensar/procurar uma palavra, que cortava o comando
# pela metade). Valor mais alto = menos cortes no meio da fala, mas cada
# comando demora um pouco mais pra ser processado (precisa desse tanto de
# silêncio pra confirmar que a fala acabou). 1.6s deixava toda resposta
# lenta; com 1.0s, uma frase que para numa palavra solta ("e", "de", "o")
# continua sendo ouvida (voice._command_loop) em vez de ser cortada.
RECOGNIZER_PAUSE_THRESHOLD_SECONDS = 1.0

DB_PATH = "nico_memory.db"
# Backup automático e criptografado do banco, fora do OneDrive. Para
# restaurar: crypto_utils.decrypt_bytes(conteúdo do .enc) -> arquivo .db.
BACKUP_FOLDER = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Nico", "backups"
)
BACKUP_EVERY_DAYS = 7
BACKUP_KEEP = 8  # guarda os 8 mais recentes (~2 meses)

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen2.5:1.5b"
OLLAMA_TIMEOUT = 180
OLLAMA_TEMPERATURE = 0.3
# Limite de tokens da resposta (se bater no limite, llm.py corta na última
# frase completa) e mantém o modelo carregado na memória por 30 min entre
# usos, para não pagar o custo de recarregar o modelo a cada pergunta.
OLLAMA_NUM_PREDICT = 140
OLLAMA_KEEP_ALIVE = "30m"

# Voz local de fallback (pyttsx3/SAPI5), usada só se a voz neural falhar
# (ex.: sem internet). No Windows deste projeto só há vozes femininas
# instaladas (Maria/pt-BR, Zira/en-US) - como o Nico agora fala português,
# o fallback usa a Maria (pt-BR), que ao menos pronuncia o idioma certo
# (índice 1/Zira seria inglês lendo texto em português, pior ainda).
VOICE_INDEX = 0

# Voz neural (Microsoft Edge Read Aloud, via biblioteca edge-tts) - mais
# natural e masculina, é a voz principal do Nico. Precisa de internet.
# "pt-BR-AntonioNeural" é a única voz masculina em pt-BR disponível no
# edge-tts hoje (confirmado via edge_tts.list_voices()) - combina bem com
# a personalidade calma e cavalheiresca/estilo Jarvis pedida para o Nico.
NEURAL_VOICE = "pt-BR-AntonioNeural"
USE_NEURAL_VOICE = True

# Cache em disco dos áudios já gerados pela voz neural (chave = texto +
# voz). Acelera bastante frases repetidas (saudações, avisos de erro,
# "poderia terminar o que estava dizendo?" etc.), já que evita chamar o
# edge-tts de novo pela rede para algo que já foi falado antes.
USE_TTS_CACHE = True
TTS_CACHE_DIR = "tts_cache"

CONTEXT_HISTORY_LIMIT = 5

# Limiares da busca de memória por palavras-chave (similaridade de Jaccard).
MATCH_THRESHOLD = 0.6
AMBIGUITY_MARGIN = 0.15
MAX_CLARIFICATION_CANDIDATES = 2

# Heurística simples para detectar comando incompleto.
MIN_COMMAND_WORDS = 2
# Comparados sem acento (ver text_utils._strip_accents), por isso aqui vão
# sem acento mesmo ("nao" cobre "não", etc.).
INCOMPLETE_TRAILING_WORDS = {
    "e", "mas", "ou", "entao", "porque", "se", "que", "quando",
    "com", "para", "de", "do", "da", "o", "a", "um", "uma",
}

# Frases que indicam um pedido para o Nico guardar um fato pessoal (ex.:
# "lembre que tenho uma prova na sexta", "não esqueça da reunião às 5").
# "você lembra" / "do que você lembra" ficam de fora de propósito - isso é
# uma pergunta (recall), não um pedido pra guardar algo novo.
REMEMBER_TRIGGERS = (
    "me lembre de", "me lembra de", "nao esqueca", "anote que", "anota que",
    "lembre que", "lembra que", "lembre", "lembra",
)
REMEMBER_RECALL_PREFIXES = ("voce lembra", "do que voce lembra", "o que voce lembra")

# --- Lembretes com hora marcada ---------------------------------------------
# Quando um REMEMBER tem uma data/hora dentro (ex.: "lembre que tenho uma
# prova na sexta às 14h"), o Nico agenda um aviso de verdade (fala em voz
# alta) pra aquele horário, em vez de só guardar o fato.
REMINDER_TIMEZONE = "America/Sao_Paulo"
# Se o texto tiver uma data mas nenhuma hora explícita (ex.: só "Friday"),
# assume esse horário local como padrão para o lembrete.
REMINDER_DEFAULT_HOUR = 9
# A cada quantos segundos o Nico verifica se algum lembrete venceu.
REMINDER_CHECK_INTERVAL_SECONDS = 30

# "timer de 10 minutos", "cronômetro de 30 segundos" - um lembrete rápido,
# sem precisar passar pelo fluxo de REMEMBER. Reaproveita a mesma tabela
# de lembretes (ver reminders.schedule_timer()).
TIMER_TRIGGERS = ("timer", "cronometro", "alarme")

# Apagar/listar por voz: "cancela o lembrete da prova", "esquece que eu
# tenho dentista", "quais são meus lembretes". Palavras soltas em qualquer
# ordem (lição da rodada 11), e o Nico sempre pede confirmação antes de apagar.
DELETE_VERBS = {
    "cancela", "cancele", "cancelar", "apaga", "apague", "apagar", "remove", "remova",
    "remover", "exclui", "exclua", "excluir", "deleta", "delete",
}
REMINDER_WORDS = {"lembrete", "lembretes", "timer", "alarme", "cronometro"}
FORGET_WORDS = {"esquece", "esqueca", "esquecer"}
CONFIRM_YES_WORDS = {"sim", "pode", "confirma", "confirmo", "isso", "claro", "apaga", "apague", "ok"}
CONFIRM_NO_WORDS = {"nao", "deixa", "cancela", "cancelar", "mantem", "mantenha"}

# "anota isso: comprar pilha" - grava o texto num arquivo do dia em
# NOTES_FOLDER (o Nico já lê essa pasta depois). Diferente de "anota que..."
# (REMEMBER), que guarda um fato no banco.
NOTE_TRIGGERS = (
    "anota isso", "anote isso", "anota ai", "anote ai", "faz uma anotacao", "faca uma anotacao",
    "nova anotacao", "toma nota", "tome nota", "tomar nota", "anotar isso", "anota pra mim", "anota para mim",
)
NOTES_LOCAL_FOLDER = "anotacoes"  # usada só se NOTES_FOLDER não estiver configurada

# "quais as notícias de hoje?", "novidades de games" - resume o arquivo mais
# recente da pesquisa diária (DOCUMENTS_FOLDER). "notícias sobre X" fica de
# fora: isso vai pra busca na web, que acha qualquer assunto.
NEWS_TRIGGERS = ("noticia", "novidades", "o que ha de novo", "o que tem de novo")
NEWS_TOPICS = {
    "tecnologia": "TECHNOLOGY", "politica": "POLITICS", "games": "GAMES", "jogos": "GAMES",
    "anime": "ANIME", "animes": "ANIME", "manga": "MANGA", "mangas": "MANGA",
    "manhwa": "MANHWA", "manhwas": "MANHWA",
}

# Janelas: atalhos de teclado do Windows, como o volume.
SHOW_DESKTOP_TRIGGERS = (
    "area de trabalho", "minimiza tudo", "minimizar tudo", "minimize tudo", "esconde as janelas",
    "esconder as janelas", "volta as janelas", "traz as janelas", "traga as janelas",
)
SWITCH_WINDOW_TRIGGERS = (
    "troca de janela", "trocar de janela", "troque de janela", "muda de janela", "mudar de janela",
    "mude de janela", "janela anterior", "volta pra janela", "volta para a janela",
)

# "modo foco" / "modo foco de 50 minutos": avisa quando acabar o foco e
# quando acabar a pausa (via lembretes); o robozinho fica no notebook.
FOCUS_WORDS = {"foco", "pomodoro", "concentracao"}  # só valem com "modo" ou verbo de parar
FOCUS_STOP_WORDS = {"pare", "parar", "encerra", "encerrar", "encerre", "termina", "terminar",
                    "sai", "sair", "desliga", "desligar"} | DELETE_VERBS
FOCUS_DEFAULT_MINUTES = 25
FOCUS_BREAK_MINUTES = 5
FOCUS_END_TEXT = "fim do foco, hora de uma pausa de {break_minutes} minutos"
FOCUS_BREAK_END_TEXT = "a pausa acabou, bora voltar"

# "o que eu tenho hoje", "minha agenda" - lista os lembretes de hoje e,
# se configurado, os eventos de hoje do Google Calendar (ver google_calendar.py).
AGENDA_TRIGGERS = ("o que eu tenho hoje", "o que tenho hoje", "minha agenda", "agenda de hoje", "meus compromissos")

# Endereço secreto no formato iCal da sua agenda do Google Calendar (ver
# google_calendar.py para como conseguir). Vazio por padrão - sem isso, a
# agenda do Nico mostra só os lembretes que você mesma pediu pra guardar.
GOOGLE_CALENDAR_ICS_URL = os.environ.get("GOOGLE_CALENDAR_ICS_URL", "")

# Login do Google (Gmail só leitura + criar eventos) - ver google_account.py.
# Vazio = recurso desligado. O token fica criptografado fora do OneDrive.
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
GOOGLE_CLIENT_FILE = os.path.join(_ENV_DIR, "google_client_secret.json")
GOOGLE_TOKEN_PATH = os.path.join(_ENV_DIR, "google_token.enc")
EMAIL_WORDS = {"email", "emails", "gmail"}
EMAIL_SEND_WORDS = {"manda", "mande", "mandar", "envia", "envie", "enviar", "escreve", "escreva", "responde", "responda"}
CALENDAR_CREATE_TRIGGERS = (
    "marca na agenda", "marca na minha agenda", "marque na agenda", "marque na minha agenda",
    "coloca na agenda", "coloca na minha agenda", "coloque na agenda", "coloque na minha agenda",
    "adiciona na agenda", "adiciona na minha agenda", "adicione na agenda", "adicione na minha agenda",
    "cria um evento", "crie um evento", "criar um evento", "agenda pra mim", "agende",
)

# "bom dia" - clima + agenda do dia numa única fala, estilo briefing matinal.
BRIEFING_TRIGGERS = ("bom dia", "resumo do dia", "me da um resumo", "me de um resumo")

# "quanto é 23 vezes 7" - calculadora (ver calculator.py). O gatilho sozinho
# não basta: só vira CALC se der pra extrair uma conta de verdade (ver
# commands.classify_command()), senão "quanto é a distância até a lua" cairia
# aqui por engano em vez de ir pro LLM.
CALC_TRIGGERS = ("quanto e", "quanto da", "calcule", "calcula", "qual o resultado de")

# --- Recursos estilo "Jarvis": abrir apps/sites, volume, print, bateria ----
# Apps conhecidos do Windows (nome falado -> comando pra abrir). Qualquer
# coisa fora dessa lista cai no SITE_SHORTCUTS ou, por último, numa busca
# no Google.
APP_SHORTCUTS = {
    "notepad": "notepad",
    "bloco de notas": "notepad",
    "calculator": "calc",
    "calculadora": "calc",
    "paint": "mspaint",
    "file explorer": "explorer",
    "explorer": "explorer",
    "explorador de arquivos": "explorer",
    "settings": "ms-settings:",
    "configuracoes": "ms-settings:",
    "task manager": "taskmgr",
    "gerenciador de tarefas": "taskmgr",
    "control panel": "control",
    "painel de controle": "control",
    "command prompt": "cmd",
    "prompt de comando": "cmd",
    "cmd": "cmd",
    "spotify": "spotify:",
}

SITE_SHORTCUTS = {
    "youtube": "https://youtube.com",
    "google": "https://google.com",
    "gmail": "https://mail.google.com",
    "github": "https://github.com",
    "whatsapp": "https://web.whatsapp.com",
    "netflix": "https://netflix.com",
    "twitter": "https://twitter.com",
    "x": "https://twitter.com",
    "reddit": "https://reddit.com",
    "wikipedia": "https://wikipedia.org",
    "instagram": "https://instagram.com",
    "facebook": "https://facebook.com",
    "tiktok": "https://tiktok.com",
    "linkedin": "https://linkedin.com",
    "discord": "https://discord.com/app",
    "telegram": "https://web.telegram.org",
    "twitch": "https://twitch.tv",
    "pinterest": "https://pinterest.com",
    "chrome": None,  # tratado à parte: abre uma aba em branco do navegador padrão
    "google chrome": None,
    "browser": None,
    "navegador": None,
}

# Vários jeitos naturais de pedir pra abrir algo em português - checados
# com startswith, então são prefixos completos (com o espaço no final).
OPEN_PREFIXES = ("abra ", "abrir ", "abre ")
UPDATE_DOCUMENT_TRIGGERS = (
    "atualize o documento",
    "atualiza o documento",
    "atualize esse documento",
    "atualiza esse documento",
    "atualize a documentacao",
    "atualiza a documentacao",
    "atualize a documentacao do nico",
    "atualize a documentacao do projeto",
    "atualize os documentos",
    "atualiza os documentos",
    "edite o documento",
    "edite esse documento",
    "edite os documentos",
    "edite a documentacao",
    "escreva no documento",
    "salve no documento",
    "salve no arquivo",
)
RESEARCH_STORAGE_TRIGGERS = (
    "salve a pesquisa no drive",
    "salva a pesquisa no drive",
    "salvar a pesquisa no drive",
    "salve a pesquisa no google drive",
    "salvar pesquisa no drive",
)
NO_MEMORY_TRIGGERS = (
    "nao salve isso na memoria",
    "nao salva isso na memoria",
    "nao guarde isso na memoria",
    "nao memorize isso",
    "sem salvar na memoria",
    "nao armazene isso na memoria",
)
OPEN_DOCUMENTATION_TRIGGERS = (
    "documentacao oficial de ", "documentacao oficial do ", "documentacao oficial da ",
    "documentacao de ", "documentacao do ", "documentacao da ",
    "docs oficiais de ", "docs de ", "docs do ", "docs da ",
)

# "toca X no youtube", "abre um vídeo de X no youtube", "procura X no
# youtube" - abre a busca do YouTube já com o termo (ver
# system_control.search_youtube()). Palavras removidas pra sobrar só o
# termo de busca de verdade.
YOUTUBE_SEARCH_FILLER_WORDS = {
    "abra", "abrir", "abre", "toca", "toque", "coloca", "coloque", "procura",
    "procure", "pesquisa", "pesquise", "busca", "busque", "um", "uma", "o",
    "a", "no", "do", "de", "por", "favor", "video", "youtube",
}

# --- "Modos de trabalho" (abrir vários sites/apps de uma vez) --------------
# "modo <nome>" (ex.: "modo trabalho", "modo estudos") abre, de uma vez,
# todos os sites/apps configurados para aquele modo - reaproveitando
# APP_SHORTCUTS/SITE_SHORTCUTS (ver system_control.open_target()).
# Cada modo vira uma variável de ambiente WORK_MODE_<NOME> no .env, com os
# itens separados por vírgula (ex.: WORK_MODE_TRABALHO=gmail,github,notion.so) -
# o nome depois de "WORK_MODE_" (em minúsculas) é o que você fala depois de
# "modo". (Isso substitui uma tentativa anterior de abrir Espaços de
# Trabalho nativos do Edge diretamente - inviável nesta versão do Edge,
# ver "Follow-up round 15" no AGENTS.md para o motivo.)
WORK_MODES = {
    key[len("WORK_MODE_"):].lower(): [item.strip() for item in value.split(",") if item.strip()]
    for key, value in os.environ.items()
    if key.startswith("WORK_MODE_") and value
}

# Controle de volume: em vez de exigir uma frase exata, basta a palavra
# "volume" (ou "som") aparecer em algum lugar da frase junto de uma destas
# palavras de direção, em qualquer ordem - assim "aumenta o volume",
# "coloca o som mais alto", "abaixa o volume" etc. todos batem.
VOLUME_KEYWORDS = {"volume", "som"}
VOLUME_UP_WORDS = {"aumenta", "aumentar", "aumente", "sobe", "suba", "alto", "mais"}
VOLUME_DOWN_WORDS = {"diminui", "diminuir", "diminua", "abaixa", "abaixe", "baixo", "reduz", "reduza", "menos"}
VOLUME_MUTE_WORDS = {"mudo", "mudar", "silencio", "silencia", "silencie"}
# Essas valem mesmo sem a palavra "volume"/"som" na frase (ex.: só "mudo"
# sozinho já é claro o suficiente).
VOLUME_MUTE_TRIGGERS = ("mudo", "silencio", "silencia")

SCREENSHOT_TRIGGERS = ("tira um print", "tire um print", "tirar um print", "captura de tela", "print da tela", "screenshot")
SCREENSHOT_FOLDER = "screenshots"

# "O que tem na minha tela?" - print enviado ao Gemini (não é salvo em disco).
SCREEN_DESCRIBE_TRIGGERS = (
    "o que tem na minha tela", "o que tem na tela", "descreva minha tela",
    "descreva a tela", "o que voce esta vendo", "o que voce ve na tela",
    "leia minha tela", "le minha tela", "olha minha tela", "olhe minha tela",
)

# Música: teclas de mídia do Windows (funciona com Spotify, YouTube, etc.).
# A frase precisa ter uma destas palavras E um verbo de ação logo no começo.
MUSIC_WORDS = {"musica", "musicas", "faixa", "som", "spotify"}
MUSIC_NEXT_WORDS = {"proxima", "proximo", "pula", "pule", "pular", "passa", "passe", "avanca", "avance"}
MUSIC_PREV_WORDS = {"anterior", "volta", "volte", "voltar"}
MUSIC_TOGGLE_WORDS = {
    "pausa", "pause", "pausar", "para", "pare", "parar", "continua", "continue",
    "retoma", "retome", "toca", "toque", "tocar", "play", "solta", "solte",
}

# Área de transferência ("resume o que eu copiei", "traduz o que copiei").
CLIPBOARD_TRIGGERS = ("que copiei", "que eu copiei", "area de transferencia", "texto copiado")
CLIPBOARD_MAX_CHARS = 8000  # cabe na cota por minuto do Groq gratuito

# "bateria" sozinho já é um gatilho claro e natural o suficiente (mesmo
# espírito da lição do round 11: preferir palavra-chave solta a frase exata).
BATTERY_TRIGGERS = ("bateria",)

# "clima"/"tempo" já estão em REALTIME_KEYWORDS (cai na busca web genérica),
# mas esses gatilhos pegam a pergunta antes disso, pra usar a API gratuita
# do Open-Meteo (mais rápida e confiável que busca + LLM pra isso).
WEATHER_TRIGGERS = (
    "previsao do tempo", "como esta o tempo", "vai chover", "esta chovendo", "clima", "quantos graus",
    "tempo amanha", "tempo pra amanha", "tempo para amanha", "tempo essa semana", "tempo nesta semana",
    "tempo da semana", "tempo na semana", "vai fazer frio", "vai fazer calor", "previsao da semana",
    "previsao pra amanha", "previsao para amanha",
)
# Cidade padrão (opcional, lida do .env). Se vazia, o Nico tenta descobrir
# a cidade atual pelo IP (ip-api.com, grátis, sem chave).
WEATHER_CITY = os.environ.get("WEATHER_CITY", "")

# --- IA na nuvem (reforço para perguntas difíceis) -------------------------
# Chaves lidas do arquivo .env (nunca comitado - já está no .gitignore).
# Onde conseguir cada uma, de graça:
#   GROQ_API_KEY   -> https://console.groq.com/keys
#   GEMINI_API_KEY -> https://aistudio.google.com/apikey
#   KIMI_API_KEY   -> https://platform.moonshot.ai/console/api-keys
#   TAVILY_API_KEY -> https://app.tavily.com (free tier, ~1000 buscas/mês)
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
# Modelo grande disponível na conta Groq do usuário no momento (confirmado
# via GET /v1/models). Modelos de IA saem de linha com frequência - se
# parar de funcionar, liste os disponíveis com esse mesmo endpoint.
GROQ_MODEL = "openai/gpt-oss-120b"

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
# 3.8-flash chegou a levar 60-90s por resposta (2026-11-21); 3.5-flash ~3s e aceita imagem.
GEMINI_MODEL = "gemini-3.5-flash"

# Kimi (Moonshot AI) - terceiro reforço em nuvem, mesmo formato de API da
# OpenAI (compatível com o mesmo jeito de chamar do Groq). Sem conta/chave
# configurada, esse passo é simplesmente pulado, como os outros.
KIMI_API_KEY = os.environ.get("KIMI_API_KEY", "")
KIMI_MODEL = "kimi-k2-0905-preview"

TAVILY_API_KEY = os.environ.get("TAVILY_API_KEY", "")

CLOUD_TIMEOUT = 30

# Palavras que indicam que a pergunta provavelmente precisa de informação
# atual/da internet (não apenas de um modelo de linguagem maior). Sem
# acento, como tudo que é comparado via normalize_text.
REALTIME_KEYWORDS = {
    "hoje", "agora", "atualmente", "atual", "ultimo", "ultima", "ultimas",
    "noticias", "clima", "tempo", "previsao", "preco", "precos", "cotacao",
    "placar", "eleicao", "acontecendo", "recente", "recentemente", "ontem",
}

# --- Documentos locais (pastas sincronizadas do Google Drive) --------------
# DOCUMENTS_FOLDER: uma tarefa agendada no Claude (rotina "Nico Research")
#   salva um resumo diário (Tecnologia, Política, Games, Animes, Mangás,
#   Manhwa) num arquivo por dia nessa pasta.
# NOTES_FOLDER: pasta de anotações manuais - solte arquivos .txt/.md/.docx
#   aqui com qualquer coisa que você queira que o Nico saiba.
# Ambas ficam vazias ("") até você configurar o Google Drive Desktop - sem
# elas, o Nico simplesmente pula essa fonte e segue funcionando normalmente.
DOCUMENTS_FOLDER = os.environ.get("DOCUMENTS_FOLDER", "")
NOTES_FOLDER = os.environ.get("NOTES_FOLDER", "")

# Lista de todas as pastas de documentos configuradas (vazias são
# ignoradas). Adicione mais aqui (e no .env) se quiser outra fonte além
# dessas duas - documents.py procura em todas elas.
DOCUMENT_FOLDERS = [folder for folder in (DOCUMENTS_FOLDER, NOTES_FOLDER) if folder]

DOCUMENT_MATCH_THRESHOLD = 0.15
DOCUMENT_SCAN_LIMIT = 30  # olha só os N arquivos mais recentes de cada pasta

# --- "Modo sério" (pesquisa de verdade e salva um relatório em arquivo) ----
# "pesquise sobre X" / "pesquisa sobre X" faz o Nico buscar na web (Tavily)
# e usar a nuvem (Groq/Gemini) pra escrever um relatório mais completo que
# uma resposta falada normal, e salva um PDF com apresentação inspirada na ABNT.
# Usa a pasta de anotações (NOTES_FOLDER) quando configurada, mantendo os PDFs
# também ficam disponíveis pro Nico reler depois (documents.py já escaneia
# essa pasta) - ou uma pasta local própria se NOTES_FOLDER não existir.
RESEARCH_TRIGGERS = (
    "modo pesquisa", "pesquise sobre", "pesquisa sobre",
    "faca uma pesquisa sobre", "pesquise a fundo sobre",
)
RESEARCH_FOLDER = NOTES_FOLDER or "pesquisas"
RESEARCH_MAX_RESULTS = 12

# --- Geração de código via Kimi ("crie um site/projeto sobre X") -----------
# Usa Kimi especificamente (não a cadeia Groq->Gemini->Kimi) - Kimi K2 é um
# modelo voltado pra código. Os arquivos gerados SEMPRE vão para esta pasta
# separada, nunca para os arquivos reais do Nico, e nunca são executados
# automaticamente - são pra revisão manual (ou, no caso de uma sugestão de
# melhoria pro próprio Nico, para revisão humana antes de aplicar de verdade
# em uma conversa com o Claude). Ver "Follow-up round 33" no AGENTS.md.
PROJECTS_FOLDER = "projetos_gerados"
CREATE_PROJECT_TRIGGERS = (
    "crie um site sobre", "crie um site para", "crie um site de",
    "crie um projeto sobre", "crie um projeto para",
    "programe um site", "programe um projeto",
    "monte um site sobre", "monte um site para", "monte um projeto sobre",
    "monte um projeto para", "faca um site sobre", "faca um site para",
    "faca um projeto sobre", "faca um projeto para",
    "sugira uma melhoria para voce", "sugira uma melhoria pra voce",
    "crie uma funcionalidade para voce", "crie uma funcionalidade pra voce",
)
# "Modo réplica": pesquisa um app existente e gera um projeto ORIGINAL
# inspirado nas telas/fluxos dele (ver code_builder.replicate_app).
REPLICA_TRIGGERS = (
    "modo replica", "clone o app", "clone o aplicativo", "clone o site",
    "faca um clone do", "faca um clone da", "faca um clone de",
    "crie um clone do", "crie um clone da", "crie um clone de",
    "faca uma replica do", "faca uma replica da", "faca uma replica de",
    "replique o app", "replique o aplicativo", "replique o site",
)
CODE_GEN_TIMEOUT = 120
GROQ_TOKENS_PER_MINUTE = 8000  # limite do plano gratuito do Groq (cabeçalho x-ratelimit-limit-tokens)
MAX_PROJECT_FILES = 25
MAX_PROJECT_FILE_BYTES = 300_000

# --- Grafo de memória (estilo "mini galáxia") -------------------------------
# Pontuação mínima de similaridade (mesma escala de MATCH_THRESHOLD) para
# desenhar uma aresta entre duas memórias no grafo. É mais baixa que
# MATCH_THRESHOLD de propósito: no grafo queremos mostrar até conexões
# fracas entre assuntos parecidos, não só "é a mesma pergunta".
GRAPH_EDGE_THRESHOLD = 0.2
