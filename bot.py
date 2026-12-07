
import os
import re
import asyncio
import logging
import tempfile
import threading

from flask import Flask
from telethon import TelegramClient, events
from telethon.sessions import StringSession

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH")
SESSION_STRING = os.getenv("SESSION_STRING")

SOURCE_CHANNEL_ID = int(os.getenv("SOURCE_CHANNEL_ID", "0"))
DEST_CHANNEL_ID = int(os.getenv("DEST_CHANNEL_ID", "0"))

app = Flask(__name__)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


@app.route("/")
def home():
    return "Username Remover Bot is Running!"


def clean_filename(filename):
    filename = os.path.basename(filename or "file")

    name, extension = os.path.splitext(filename)

    name = re.sub(r'@\w+', '', name)
    name = re.sub(r'\s+', ' ', name)
    name = name.strip(" ._-")

    if not name:
        name = "cleaned_file"

    return name + extension


async def process_file(client, event):

    if not event.file:
        return

    try:
        original_name = event.file.name or "file"
        cleaned_name = clean_filename(original_name)

        logging.info("New file detected: %s", original_name)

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
                logging.error("Download failed!")
                return

            logging.info("Download completed: %s", cleaned_name)

            await client.send_file(
                entity=DEST_CHANNEL_ID,
                file=downloaded,
                caption=event.message.message or None,
                force_document=True
            )

            logging.info(
                "UPLOAD SUCCESSFUL: %s",
                cleaned_name
            )

    except Exception:
        logging.exception("File processing failed")


async def main():

    client = TelegramClient(
        StringSession(SESSION_STRING),
        API_ID,
        API_HASH,
        connection_retries=10,
        request_retries=10,
        retry_delay=5,
        auto_reconnect=True,
        timeout=120
    )

    await client.start()

    logging.info("USER SESSION CONNECTED!")
    logging.info("Username Remover Started!")

    @client.on(events.NewMessage(
        chats=SOURCE_CHANNEL_ID,
        incoming=True
    ))
    async def file_handler(event):

        await process_file(client, event)

    logging.info("Waiting for files in Source Channel...")

    await client.run_until_disconnected()


def run_bot():
    asyncio.run(main())


if not all([
    API_ID,
    API_HASH,
    SESSION_STRING,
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
