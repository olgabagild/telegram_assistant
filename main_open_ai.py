import logging
import asyncio

from openai import OpenAI
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, filters, ContextTypes

from src import OPENAI_API_KEY, ASSISTANT_ID, TELEGRAM_TOKEN

# Инициализация клиента OpenAI
client = OpenAI(api_key=OPENAI_API_KEY)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Словарь для хранения пользовательских потоков
user_threads = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я стилист и типолог, работаю по системе Двин Ларсон.\n\n"
        "Я задам тебе серию вопросов, чтобы определить твой типаж.\n\n"
        "Вопрос 1: Какое общее впечатление ты производишь внешне?\n"
        "Например: мягкое или более собранное, спокойное или динамичное, "
        "женственное/мужественное, строгое или расслабленное."
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_message = update.message.text
    user_id = update.message.from_user.id
    status_msg = await update.message.reply_text("Обрабатываю ответ...")

    try:
        thread_id = user_threads.get(user_id)
        if not thread_id:
            # Создание нового потока в OpenAI
            thread = await asyncio.to_thread(client.beta.threads.create)
            thread_id = thread.id
            user_threads[user_id] = thread_id

        # Отправка сообщения пользователя
        await asyncio.to_thread(
            client.beta.threads.messages.create,
            thread_id=thread_id,
            role="user",
            content=user_message
        )

        # Запуск ассистента
        run = await asyncio.to_thread(
            client.beta.threads.runs.create,
            thread_id=thread_id,
            assistant_id=ASSISTANT_ID
        )

        # Ожидание завершения run
        while run.status in ("queued", "in_progress"):
            await asyncio.sleep(1)
            run = await asyncio.to_thread(
                client.beta.threads.runs.retrieve,
                thread_id=thread_id,
                run_id=run.id
            )

        # Получение сообщений ассистента
        messages = await asyncio.to_thread(
            client.beta.threads.messages.list,
            thread_id=thread_id
        )

        response_texts = [
            msg.content[0].text.value
            for msg in reversed(messages.data)
            if msg.role == "assistant"
        ]

        response = "\n".join(response_texts) if response_texts else "Нет ответа от ассистента."
        await status_msg.edit_text(response)

    except Exception as e:
        logger.error(e)
        await update.message.reply_text("Ошибка при обработке запроса. Попробуйте позже.")

def main():
    # Создание приложения Telegram
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

    # Регистрация обработчиков
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("✅ Бот запущен!")
    # Запуск бота
    app.run_polling()

if __name__ == "__main__":
    main()
