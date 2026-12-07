
import os
import re
import asyncio
import logging
import tempfile
import threading

from flask import Flask
from telethon import TelegramClient, events

BOT_TOKEN = os.getenv("BOT_TOKEN")
BOT_TOKEN_2 = os.getenv("BOT_TOKEN_2")

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH")

SOURCE_CHANNEL_ID = int(os.getenv("SOURCE_CHANNEL_ID", "0"))
DEST_CHANNEL_ID = int(os.getenv("DEST_CHANNEL_ID", "0"))

app = Flask(__name__)

logging.basicConfig(level=logging.INFO)


@app.route("/")
def home():
    return "Two Bot Auto Username Remover is Running!"


def clean_filename(filename):
    name, extension = os.path.splitext(filename)

    name = re.sub(r'@\w+', '', name)
    name = re.sub(r'\s+', ' ', name)
    name = name.strip(" ._-")

    if not name:
        name = "cleaned_file"

    return name + extension


async def process_file(client, event, worker_name):

    if not event.file:
        return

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
                logging.error("%s: Download failed", worker_name)
                return

            await client.send_file(
                entity=DEST_CHANNEL_ID,
                file=downloaded,
                caption=event.message.message or None,
                force_document=True
            )

            logging.info(
                "%s: Clean file sent successfully!",
                worker_name
            )

    except Exception:
        logging.exception("%s: File processing failed", worker_name)


async def main():

    client1 = TelegramClient(
        "worker_one",
        API_ID,
        API_HASH,
        connection_retries=10,
        request_retries=10,
        retry_delay=5,
        auto_reconnect=True,
        timeout=60
    )

    client2 = TelegramClient(
        "worker_two",
        API_ID,
        API_HASH,
        connection_retries=10,
        request_retries=10,
        retry_delay=5,
        auto_reconnect=True,
        timeout=60
    )

    @client1.on(events.NewMessage(
        chats=SOURCE_CHANNEL_ID,
        incoming=True
    ))
    async def worker_one(event):

        # Worker 1 handles even message IDs
        if event.id % 2 == 0:
            await process_file(client1, event, "Worker 1")

    @client2.on(events.NewMessage(
        chats=SOURCE_CHANNEL_ID,
        incoming=True
    ))
    async def worker_two(event):

        # Worker 2 handles odd message IDs
        if event.id % 2 == 1:
            await process_file(client2, event, "Worker 2")

    await client1.start(bot_token=BOT_TOKEN)
    logging.info("Bot 1 Started!")

    await client2.start(bot_token=BOT_TOKEN_2)
    logging.info("Bot 2 Started!")

    logging.info("Two Bot Auto Username Remover Started!")

    await asyncio.gather(
        client1.run_until_disconnected(),
        client2.run_until_disconnected()
    )


def run_bot():
    asyncio.run(main())


if not all([
    BOT_TOKEN,
    BOT_TOKEN_2,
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
