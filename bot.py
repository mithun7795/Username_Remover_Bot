
import os
import re
import asyncio
import tempfile
import threading
import logging

from flask import Flask
from telethon import TelegramClient, events

BOT_TOKEN = os.getenv("BOT_TOKEN")
API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH")

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

@app.route("/")
def home():
    return "Username Remover Bot is running!"

def run_bot():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    client = TelegramClient(
        "username_remover",
        API_ID,
        API_HASH,
        loop=loop
    )

    @client.on(events.NewMessage(incoming=True))
    async def remove_username(event):
        media = event.file

        if not media or not media.name:
            return

        old_name = os.path.basename(media.name)

        new_name = re.sub(r"@[A-Za-z0-9_]+", "", old_name)
        new_name = re.sub(r"\s+", " ", new_name).strip()

        if not new_name:
            new_name = "file"

        folder = tempfile.mkdtemp()
        file_path = os.path.join(folder, new_name)

        try:
            await event.reply("⏳ Processing your file...")

            await client.download_media(
                event.message,
                file=file_path
            )

            await client.send_file(
                event.chat_id,
                file_path,
                caption=f"✅ Filename cleaned: {new_name}",
                force_document=True
            )

        except Exception:
            logging.exception("File processing failed")
            await event.reply(
                "❌ File processing failed. Please try again."
            )

        finally:
            if os.path.exists(file_path):
                os.remove(file_path)
            if os.path.exists(folder):
                os.rmdir(folder)

    client.start(bot_token=BOT_TOKEN)
    logging.info("Bot started")
    client.run_until_disconnected()

if not BOT_TOKEN or not API_ID or not API_HASH:
    raise RuntimeError("BOT_TOKEN, API_ID and API_HASH are required")

threading.Thread(target=run_bot, daemon=True).start()
