
import os
import asyncio
import threading
import logging

from flask import Flask
from telethon import TelegramClient, events

BOT_TOKEN = os.getenv("BOT_TOKEN")
API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH")

SOURCE_CHANNEL_ID = int(os.getenv("SOURCE_CHANNEL_ID", "0"))
DEST_CHANNEL_ID = int(os.getenv("DEST_CHANNEL_ID", "0"))

app = Flask(__name__)

logging.basicConfig(level=logging.INFO)


@app.route("/")
def home():
    return "Auto Forward Bot is Running!"


def run_bot():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    client = TelegramClient(
        "auto_forward_bot",
        API_ID,
        API_HASH
    )

    @client.on(events.NewMessage(
        chats=SOURCE_CHANNEL_ID,
        incoming=True
    ))
    async def auto_forward(event):

        if not event.file:
            return

        try:
            await client.send_file(
                entity=DEST_CHANNEL_ID,
                file=event.media,
                caption=event.message.message or None
            )

            logging.info("File copied successfully without forward tag!")

        except Exception:
            logging.exception("File copy failed!")

    client.start(bot_token=BOT_TOKEN)

    logging.info("Auto Forward Bot Started!")

    client.run_until_disconnected()


if not all([
    BOT_TOKEN,
    API_ID,
    API_HASH,
    SOURCE_CHANNEL_ID,
    DEST_CHANNEL_ID
]):
    raise RuntimeError("Required Environment Variables are Missing!")

threading.Thread(
    target=run_bot,
    daemon=True
).start()
