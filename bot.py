import os
import logging
import requests
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# --- НАСТРОЙКИ (ЗАМЕНИТЕ НА СВОИ ДАННЫЕ) ---
# Ваш username в Telegram (без @) для кнопки связи
DEV_USERNAME = "MyFishingDev"   # <-- ВСТАВЬТЕ СВОЙ USERNAME
# ---------------------------------------------

# --- ФУНКЦИИ ДЛЯ РАСЧЁТА ПРОГНОЗА ---
def get_moon_phase():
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
    # Давление
    if 740 <= pressure_mm <= 760:
        score += 15
    elif pressure_mm < 730 or pressure_mm > 770:
        score -= 15
    # Температура
    if 15 <= temp <= 25:
        score += 10
    elif temp < 5 or temp > 30:
        score -= 10
    # Ветер
    if wind_speed < 2:
        score += 5
    elif wind_speed > 10:
        score -= 10
    # Луна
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
        "Просто отправь мне координаты места в формате:\n"
        "`широта, долгота`\n\n"
        "Например: `55.75, 37.62`\n"
        "Я пришлю прогноз клёва на сегодня.",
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

async def handle_coordinates(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    # Пробуем распарсить координаты
    parts = text.split(',')
    if len(parts) != 2:
        await update.message.reply_text(
            "❌ Не распознано. Введите координаты в формате:\n"
            "`широта, долгота`\n"
            "Например: `55.75, 37.62`",
            parse_mode="Markdown"
        )
        return
    try:
        lat = float(parts[0].strip())
        lon = float(parts[1].strip())
    except ValueError:
        await update.message.reply_text("❌ Ошибка: координаты должны быть числами.")
        return

    await update.message.reply_text("🔍 Получаю прогноз погоды...")
    temp, pressure, wind = get_weather(lat, lon)
    if temp is None:
        await update.message.reply_text("❌ Не удалось получить данные о погоде. Попробуйте позже.")
        return

    moon_phase = get_moon_phase()
    bite_score = calculate_bite_forecast(temp, pressure, wind, moon_phase)

    # Оценка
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
        f"📍 **Прогноз для вашего места:**\n\n"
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
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_coordinates))

    print("Бот запущен и готов к работе...")
    app.run_polling()

if __name__ == '__main__':
    main()
