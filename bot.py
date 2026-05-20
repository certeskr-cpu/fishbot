import os
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

# Настройка логирования (для отслеживания работы)
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# Команда /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🐟 Привет! Я бот для прогноза клёва.\n\n"
        "Напишите координаты места (широта, долгота), чтобы я прислал прогноз.\n"
        "Пока я умею немного, но буду развиваться!"
    )

# Команда /support
async def support_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Замените 'MyFishingDev' на ваш Telegram username (без @)
    dev_username = "ladinsky91"
    
    keyboard = [
        [InlineKeyboardButton("📝 Написать пожелание", url=f"https://t.me/{dev_username}")],
        [InlineKeyboardButton("🤝 Поддержать проект", url=f"https://t.me/{dev_username}")],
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

def main():
    # Токен будет взят из переменных окружения, которые мы укажем на хостинге
    token = os.getenv('BOT_TOKEN')
    if not token:
        raise ValueError("BOT_TOKEN не задан!")
    
    application = ApplicationBuilder().token(token).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("support", support_command))

    print("Бот запущен и готов к работе...")
    # Запускаем бота в режиме long polling (он будет слушать сообщения)
    application.run_polling()

if __name__ == '__main__':
    main()