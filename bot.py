
import os
import re
import asyncio
import logging
import threading

from flask import Flask
from telethon import TelegramClient, events
from telethon.sessions import StringSession
from telethon.tl import types

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH")
SESSION_STRING = os.getenv("SESSION_STRING")

SOURCE_CHANNEL_ID = int(os.getenv("SOURCE_CHANNEL_ID", "0"))
DEST_CHANNEL_ID = int(os.getenv("DEST_CHANNEL_ID", "0"))

MAX_PARALLEL_FILES = 3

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


def clean_caption(caption):
    if not caption:
        return None

    caption = re.sub(r'@\w+', '', caption)
    caption = re.sub(r'\s+', ' ', caption).strip()

    return caption or None


async def process_file(client, message, semaphore):

    async with semaphore:

        try:
            if not message.file:
                logging.info("Source message has no file.")
                return

            original_name = message.file.name or "file"
            cleaned_name = clean_filename(original_name)

            logging.info("New file detected: %s", original_name)

            media = message.media
            attributes = None

            if isinstance(media, types.MessageMediaDocument):

                attributes = list(media.document.attributes)

                filename_found = False

                for index, attribute in enumerate(attributes):

                    if isinstance(
                        attribute,
                        types.DocumentAttributeFilename
                    ):
                        attributes[index] = (
                            types.DocumentAttributeFilename(
                                cleaned_name
                            )
                        )
                        filename_found = True

                if not filename_found:
                    attributes.append(
                        types.DocumentAttributeFilename(
                            cleaned_name
                        )
                    )

            await client.send_file(
                entity=DEST_CHANNEL_ID,
                file=media,
                caption=clean_caption(message.message),
                force_document=True,
                attributes=attributes
            )

            logging.info(
                "FAST SEND SUCCESSFUL: %s",
                cleaned_name
            )

        except Exception:
            logging.exception("FAST SEND FAILED")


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
    logging.info("FAST MODE STARTED!")

    semaphore = asyncio.Semaphore(MAX_PARALLEL_FILES)
    active_tasks = set()

    @client.on(events.NewMessage)
    async def file_handler(event):

        if event.is_channel:
            logging.info(
                "Channel update received: chat_id=%s",
                event.chat_id
            )

        if event.chat_id != SOURCE_CHANNEL_ID:
            return

        logging.info("SOURCE CHANNEL MESSAGE RECEIVED!")

        task = asyncio.create_task(
            process_file(client, event.message, semaphore)
        )

        active_tasks.add(task)
        task.add_done_callback(active_tasks.discard)

    logging.info("Waiting for files in Source Channel...")
    logging.info(
        "Maximum parallel files: %s",
        MAX_PARALLEL_FILES
    )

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
