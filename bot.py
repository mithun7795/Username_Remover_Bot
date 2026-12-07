
import os
import re
import asyncio
import logging
import tempfile
import threading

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
    return "Auto Username Remover Bot is Running!"


def clean_filename(filename):
    name, extension = os.path.splitext(filename)

    name = re.sub(r'@\w+', '', name)
    name = re.sub(r'\s+', ' ', name)
    name = name.strip(" ._-")

    if not name:
        name = "cleaned_file"

    return name + extension


def run_bot():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    file_lock = asyncio.Lock()

    client = TelegramClient(
        "auto_forward_bot",
        API_ID,
        API_HASH,
        connection_retries=10,
        request_retries=10,
        retry_delay=5,
        auto_reconnect=True,
        timeout=60
    )

    @client.on(events.NewMessage(
        chats=SOURCE_CHANNEL_ID,
        incoming=True
    ))
    async def auto_copy(event):

        if not event.file:
            return

        async with file_lock:
            try:
                original_name = event.file.name or "file"
                cleaned_name = clean_filename(original_name)

                with tempfile.TemporaryDirectory() as temp_dir:

                    file_path = os.path.join(
                        temp_dir,
                        cleaned_name
                    )

                    downloaded = await client.download_media(
                        event.message,
                        file=file_path
                    )

                    if not downloaded:
                        logging.error("File download failed!")
                        return

                    await client.send_file(
                        entity=DEST_CHANNEL_ID,
                        file=downloaded,
                        caption=event.message.message or None,
                        force_document=True
                    )

                    logging.info(
                        "Clean file sent successfully!"
                    )

            except Exception:
                logging.exception("File processing failed!")

    client.start(bot_token=BOT_TOKEN)

    logging.info("Auto Username Remover Bot Started!")

    client.run_until_disconnected()


if not all([
    BOT_TOKEN,
    API_ID,
    API_HASH,
    SOURCE_CHANNEL_ID,
    DEST_CHANNEL_ID
]):
    raise RuntimeError(
        "Required Environment Variables are Missing!"
    )


threading.Thread(
    target=run_bot,
    daemon=True
).start()
