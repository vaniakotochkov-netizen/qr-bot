import os
import io
import logging
from telegram import Update, InputFile
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from PIL import Image
from pyzbar.pyzbar import decode
import qrcode

TOKEN = os.environ.get("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome = (
        "👋 Привет! Я QR-бот!\n\n"
        "📷 *Сканировать QR:*\n"
        "→ Отправь мне фото с QR-кодом\n"
        "→ Или перешли сообщение с картинкой\n\n"
        "🔲 *Создать QR:*\n"
        "→ Напиши /qr и текст или ссылку\n"
        "→ Пример: `/qr https://google.com`\n\n"
        "Попробуй прямо сейчас! 👇"
    )
    await update.message.reply_text(welcome, parse_mode="Markdown")

# /help
async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "📖 *Команды:*\n\n"
        "/start — Начать\n"
        "/qr текст — Создать QR-код\n"
        "/help — Помощь\n\n"
        "📷 Просто отправь фото — я найду QR-код!"
    )
    await update.message.reply_text(text, parse_mode="Markdown")

# Generate QR
async def generate_qr(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "❌ Напиши текст после команды\n\nПример: `/qr https://google.com`",
            parse_mode="Markdown"
        )
        return

    text = " ".join(context.args)

    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")

    bio = io.BytesIO()
    img.save(bio, format="PNG")
    bio.seek(0)

    await update.message.reply_photo(
        photo=InputFile(bio, filename="qrcode.png"),
        caption=f"✅ QR-код создан!\n\n📝 Содержимое:\n`{text}`",
        parse_mode="Markdown"
    )

# Scan QR from photo
async def scan_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🔍 Сканирую...")

    try:
        if update.message.photo:
            photo = update.message.photo[-1]
        elif update.message.document and update.message.document.mime_type and update.message.document.mime_type.startswith("image"):
            photo = update.message.document
        else:
            await update.message.reply_text("❌ Отправь фото с QR-кодом")
            return

        file = await context.bot.get_file(photo.file_id)
        bio = io.BytesIO()
        await file.download_to_memory(bio)
        bio.seek(0)

        image = Image.open(bio)

        # Try multiple approaches for better detection
        results = decode(image)

        # If no results, try converting to grayscale
        if not results:
            gray = image.convert("L")
            results = decode(gray)

        # Try with increased size
        if not results:
            bigger = image.resize((image.width * 2, image.height * 2))
            results = decode(bigger)

        if results:
            response = f"✅ Найдено QR-кодов: {len(results)}\n\n"
            for i, result in enumerate(results, 1):
                data = result.data.decode("utf-8", errors="replace")
                qr_type = result.type

                if len(results) > 1:
                    response += f"*{i}.* "

                response += f"📦 Тип: `{qr_type}`\n"
                response += f"📝 Данные:\n`{data}`\n"

                if data.startswith(("http://", "https://", "www.")):
                    response += f"🔗 [Открыть ссылку]({data})\n"

                response += "\n"

            await update.message.reply_text(response, parse_mode="Markdown", disable_web_page_preview=True)
        else:
            await update.message.reply_text(
                "❌ QR-код не найден\n\n"
                "💡 *Советы:*\n"
                "• Сделай фото ближе к QR-коду\n"
                "• Убедись что код не размытый\n"
                "• Попробуй при хорошем освещении",
                parse_mode="Markdown"
            )

    except Exception as e:
        logger.error(f"Error: {e}")
        await update.message.reply_text("⚠️ Ошибка при обработке. Попробуй другое фото.")

# Handle text messages (not commands)
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "💡 Что я умею:\n\n"
        "📷 Отправь *фото* — я найду QR-код\n"
        "🔲 Напиши `/qr текст` — я создам QR-код",
        parse_mode="Markdown"
    )

def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("qr", generate_qr))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.IMAGE, scan_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    logger.info("Bot started!")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
