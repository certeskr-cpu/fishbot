import os
import logging
import requests
from datetime import datetime
from geopy.geocoders import Nominatim
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# ========== НАСТРОЙКИ (ЗАМЕНИ НА СВОИ ДАННЫЕ) ==========
# Твой username в Telegram (без @) для кнопки связи
DEV_USERNAME = "MyFishingDev"
# ========================================================

# --- ИНИЦИАЛИЗАЦИЯ ГЕОКОДЕРА (преобразует название города в координаты) ---
geolocator = Nominatim(user_agent="fishing_forecast_bot")

# --- ФУНКЦИЯ ДЛЯ ПОЛУЧЕНИЯ КООРДИНАТ ПО НАЗВАНИЮ ГОРОДА ---
async def get_coordinates(city_name: str):
    """Возвращает (широта, долгота) для указанного города или None, если город не найден"""
    try:
        location = geolocator.geocode(city_name, language="ru")
        if location:
            return location.latitude, location.longitude
        return None, None
    except Exception as e:
        logging.error(f"Ошибка геокодинга: {e}")
        return None, None

# --- ОСТАЛЬНЫЕ ФУНКЦИИ (фаза луны, прогноз, погода) ---
def get_moon_phase():
    # Формула фазы луны: метод для расчета на основе даты, полученный на предыдущих шагах
    today = datetime.now()
    diff = (today - datetime(2000, 1, 6)).days
    phase = diff % 29.53
    if phase < 1.84:
        return "🌑 Новолуние"
    elif phase < 5.53:
        return "🌒 Молодая луна"
    elif phase < 9.22:
        return "🌓 Первая четверть"
    elif phase < 12.91:
        return "🌔 Прибывающая луна"
    elif phase < 16.6:
        return "🌕 Полнолуние"
    elif phase < 20.29:
        return "🌖 Убывающая луна"
    elif phase < 23.98:
        return "🌗 Последняя четверть"
    else:
        return "🌘 Старая луна"

def calculate_bite_forecast(temp, pressure_hpa, wind_speed, moon_phase):
    pressure_mm = pressure_hpa * 0.75006
    score = 50

    if 740 <= pressure_mm <= 760:
        score += 15
    elif pressure_mm < 730 or pressure_mm > 770:
        score -= 15

    if 15 <= temp <= 25:
        score += 10
    elif temp < 5 or temp > 30:
        score -= 10

    if wind_speed < 2:
        score += 5
    elif wind_speed > 10:
        score -= 10

    if "Новолуние" in moon_phase or "Полнолуние" in moon_phase:
        score += 5

    return max(0, min(100, score))

def get_weather(lat, lon):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "temperature_2m,pressure_msl,windspeed_10m",
        "timezone": "auto",
        "forecast_days": 1
    }
    try:
        resp = requests.get(url, params=params)
        if resp.status_code == 200:
            data = resp.json()
            now = datetime.now()
            current_hour = now.strftime("%Y-%m-%dT%H:00")
            hourly = data["hourly"]
            if current_hour in hourly["time"]:
                idx = hourly["time"].index(current_hour)
            else:
                idx = 0
            temp = hourly["temperature_2m"][idx]
            pressure = hourly["pressure_msl"][idx]
            wind = hourly["windspeed_10m"][idx]
            return temp, pressure, wind
    except Exception as e:
        logging.error(f"Ошибка погоды: {e}")
    return None, None, None

# --- ОБРАБОТЧИКИ КОМАНД ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🐟 Привет! Я бот для прогноза клёва.\n\n"
        "Просто отправь мне название города (на русском или английском).\n"
        "Например: `Новокузнецк` или `Moscow`\n"
        "Я сам найду его координаты и пришлю прогноз клёва на сегодня.",
        parse_mode="Markdown"
    )

async def support_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("📝 Написать пожелание", url=f"https://t.me/{DEV_USERNAME}")],
        [InlineKeyboardButton("🤝 Поддержать проект", url=f"https://t.me/{DEV_USERNAME}")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "📬 *Связь с разработчиком*\n\n"
        "• Нажмите «Написать пожелание», чтобы отправить идею.\n"
        "• «Поддержать проект» — напишите мне, я расскажу, как вы можете помочь.\n"
        "Спасибо за обратную связь! 🙌",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

async def handle_city(update: Update, context: ContextTypes.DEFAULT_TYPE):
    city_name = update.message.text.strip()
    if not city_name:
        await update.message.reply_text("Пожалуйста, напиши название города.")
        return

    # Сообщаем пользователю, что начали поиск
    await update.message.reply_text(f"🔍 Ищу город {city_name}...")

    # Получаем координаты города через геокодер
    lat, lon = await get_coordinates(city_name)
    if lat is None or lon is None:
        await update.message.reply_text(
            f"❌ Не удалось найти город «{city_name}». Попробуйте написать название на другом языке или уточнить."
        )
        return

    await update.message.reply_text(f"📍 Город найден! Теперь получаю прогноз погоды...")
    temp, pressure, wind = get_weather(lat, lon)
    if temp is None:
        await update.message.reply_text("❌ Не удалось получить данные о погоде. Попробуйте позже.")
        return

    moon_phase = get_moon_phase()
    bite_score = calculate_bite_forecast(temp, pressure, wind, moon_phase)

    # Оценка клёва
    if bite_score >= 80:
        rating = "🔥 Отличный клёв! Самое время на рыбалку!"
    elif bite_score >= 60:
        rating = "👍 Хороший клёв. Рыба будет активна."
    elif bite_score >= 40:
        rating = "🤔 Средний клёв. Шанс есть, но не гарантирован."
    elif bite_score >= 20:
        rating = "⚠️ Слабый клёв. Возможно, стоит выбрать другое время."
    else:
        rating = "❌ Прогноз плохой. Лучше остаться дома и подготовить снасти."

    pressure_mm = pressure * 0.75006
    answer = (
        f"📍 **Прогноз для города {city_name}**\n\n"
        f"🌡 Температура: {temp:.1f}°C\n"
        f"📈 Давление: {pressure:.0f} гПа ({pressure_mm:.0f} мм рт. ст.)\n"
        f"💨 Ветер: {wind:.1f} м/с\n"
        f"🌙 Луна: {moon_phase}\n\n"
        f"🎣 **Клёв:** {bite_score}%\n"
        f"{rating}"
    )
    await update.message.reply_text(answer, parse_mode="Markdown")

# --- ГЛАВНАЯ ФУНКЦИЯ ---
def main():
    token = os.getenv('BOT_TOKEN')
    if not token:
        raise ValueError("BOT_TOKEN не задан!")

    app = ApplicationBuilder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("support", support_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_city))

    print("Бот запущен и готов к работе...")
    app.run_polling()

if __name__ == '__main__':
    main()
