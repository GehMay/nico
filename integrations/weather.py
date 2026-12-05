import requests

from core.config import WEATHER_CITY

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
IP_GEOLOCATION_URL = "http://ip-api.com/json"

# Códigos de tempo da WMO usados pelo Open-Meteo - versão resumida, só o
# suficiente para uma frase curta e natural.
_WEATHER_CODES = {
    0: "céu limpo",
    1: "praticamente limpo",
    2: "parcialmente nublado",
    3: "nublado",
    45: "neblina",
    48: "neblina",
    51: "chuvisco leve",
    53: "chuvisco",
    55: "chuvisco forte",
    61: "chuva leve",
    63: "chuva",
    65: "chuva forte",
    71: "neve leve",
    73: "neve",
    75: "neve forte",
    80: "pancadas de chuva",
    81: "pancadas de chuva",
    82: "pancadas de chuva fortes",
    95: "trovoadas",
    96: "trovoadas com granizo",
    99: "trovoadas com granizo forte",
}


def _describe_weather_code(code):
    return _WEATHER_CODES.get(code, "tempo fora do comum")


def _detect_city_by_ip():
    response = requests.get(IP_GEOLOCATION_URL, timeout=10)
    response.raise_for_status()
    data = response.json()
    if data.get("status") != "success":
        raise RuntimeError("IP geolocation failed")
    return data["city"], data["lat"], data["lon"]


def _geocode_city(city):
    response = requests.get(GEOCODING_URL, params={"name": city, "count": 1}, timeout=10)
    response.raise_for_status()
    results = response.json().get("results")
    if not results:
        raise RuntimeError(f"Could not find coordinates for '{city}'")
    result = results[0]
    return result["name"], result["latitude"], result["longitude"]


def _locate():
    return _geocode_city(WEATHER_CITY) if WEATHER_CITY else _detect_city_by_ip()


_WEEKDAYS_SHORT = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")


def get_forecast_report(week=False):
    """Previsão de amanhã, ou dos próximos 7 dias com week=True, numa fala
    curta. Mesmo serviço gratuito do clima atual (Open-Meteo)."""
    import datetime

    city, lat, lon = _locate()
    response = requests.get(
        FORECAST_URL,
        params={
            "latitude": lat,
            "longitude": lon,
            "daily": "weathercode,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "timezone": "auto",
            "forecast_days": 8,
        },
        timeout=10,
    )
    response.raise_for_status()
    daily = response.json()["daily"]

    def day(i):
        rain = daily["precipitation_probability_max"][i]
        rain_text = f", {rain}% de chance de chuva" if rain else ""
        return (
            f"{_describe_weather_code(daily['weathercode'][i])}, "
            f"de {round(daily['temperature_2m_min'][i])} a {round(daily['temperature_2m_max'][i])} graus{rain_text}"
        )

    if not week:
        return f"Amanhã em {city}: {day(1)}."
    parts = []
    for i in range(1, 8):
        weekday = _WEEKDAYS_SHORT[datetime.date.fromisoformat(daily["time"][i]).weekday()]
        parts.append(f"{weekday}, {day(i)}")
    return f"Previsão da semana em {city}: " + "; ".join(parts) + "."


def get_weather_report():
    """Retorna uma frase curta com o clima atual, usando WEATHER_CITY (do
    .env) ou, se vazio, a cidade detectada pelo IP. Levanta uma exceção se
    algo falhar - quem chama decide o que fazer (ex.: cair pra busca web).
    """
    city, lat, lon = _locate()

    response = requests.get(
        FORECAST_URL,
        params={
            "latitude": lat,
            "longitude": lon,
            "current_weather": "true",
            "temperature_unit": "celsius",
        },
        timeout=10,
    )
    response.raise_for_status()
    current = response.json()["current_weather"]

    description = _describe_weather_code(current["weathercode"])
    temperature = round(current["temperature"])

    return f"Agora está {temperature} graus Celsius, com {description}, em {city}."
