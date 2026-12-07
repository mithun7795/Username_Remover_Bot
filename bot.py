
import os
import re
import asyncio
import logging
import threading
import tempfile

from flask import Flask
from telethon import TelegramClient, events
from telethon.sessions import StringSession

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH")
SESSION_STRING = os.getenv("SESSION_STRING")

SOURCE_CHANNEL_ID = int(os.getenv("SOURCE_CHANNEL_ID", "0"))
DEST_CHANNEL_ID = int(os.getenv("DEST_CHANNEL_ID", "0"))

NEW_USERNAME = "@Movies_file_group"
MAX_PARALLEL_FILES = 1

app = Flask(__name__)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


@app.route("/")
def home():
    return "Username Rename Bot is Running!"


def clean_filename(old_name):
    name, extension = os.path.splitext(old_name)

    # Remove old usernames
    name = re.sub(r"@\w+", "", name)

    # Add the new username
    name = name.strip(" _-.")
    new_name = f"{name}_{NEW_USERNAME}{extension}"

    return new_name


async def process_file(client, message, semaphore):

    async with semaphore:
        try:
            if not message.file:
                return

            old_name = message.file.name or "Telegram_File"

            new_name = clean_filename(old_name)

            logging.info("SOURCE FILE RECEIVED!")
            logging.info("OLD NAME: %s", old_name)
            logging.info("NEW NAME: %s", new_name)

            with tempfile.TemporaryDirectory() as temp_dir:

                file_path = os.path.join(temp_dir, new_name)

                logging.info("DOWNLOADING FILE...")

                downloaded = await client.download_media(
                    message,
                    file=file_path
                )

                if not downloaded:
                    logging.error("DOWNLOAD FAILED!")
                    return

                logging.info("DOWNLOAD COMPLETE!")
                logging.info("UPLOADING RENAMED FILE...")

                await client.send_file(
                    entity=DEST_CHANNEL_ID,
                    file=downloaded,
                    force_document=True,
                    caption=message.message or ""
                )

                logging.info("RENAMED FILE SENT SUCCESSFULLY!")

        except Exception:
            logging.exception("FILE PROCESSING FAILED!")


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
    await client.get_me()

    logging.info("USER SESSION CONNECTED!")
    logging.info("USERNAME RENAME BOT STARTED!")

    semaphore = asyncio.Semaphore(MAX_PARALLEL_FILES)

    @client.on(events.NewMessage)
    async def file_handler(event):

        if event.chat_id != SOURCE_CHANNEL_ID:
            return

        if not event.message.file:
            return

        asyncio.create_task(
            process_file(client, event.message, semaphore)
        )

    logging.info("Waiting for files in Source Channel...")

    await client.run_until_disconnected()


def run_bot():
    try:
        asyncio.run(main())
    except Exception:
        logging.exception("BOT THREAD STOPPED!")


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
