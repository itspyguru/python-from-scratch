import os

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, MenuButtonWebApp, WebAppInfo
from telegram.ext import Application, CommandHandler

load_dotenv()
APP_URL = os.environ["PUBLIC_URL"]


async def start(update, context):
    button = InlineKeyboardButton("✨ Open Sticker Studio", web_app=WebAppInfo(url=APP_URL))
    await update.message.reply_text(
        "Describe anything and I'll turn it into a sticker.",
        reply_markup=InlineKeyboardMarkup([[button]]),
    )


async def setup(app):
    await app.bot.set_chat_menu_button(menu_button=MenuButtonWebApp("Stickers", WebAppInfo(url=APP_URL)))


app = Application.builder().token(os.environ["TELEGRAM_BOT_TOKEN"]).post_init(setup).build()
app.add_handler(CommandHandler("start", start))
app.run_polling()
