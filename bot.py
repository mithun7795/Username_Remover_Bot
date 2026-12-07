
import os
import asyncio
import logging
import threading

from flask import Flask
from telethon import TelegramClient, events
from telethon.sessions import StringSession

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH")
SESSION_STRING = os.getenv("SESSION_STRING")

SOURCE_CHANNEL_ID = int(os.getenv("SOURCE_CHANNEL_ID", "0"))
DEST_CHANNEL_ID = int(os.getenv("DEST_CHANNEL_ID", "0"))

MAX_PARALLEL_FILES = 1

app = Flask(__name__)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


@app.route("/")
def home():
    return "Direct Forward Bot is Running!"


async def process_file(client, message, semaphore):

    async with semaphore:
        try:
            if not message.file:
                logging.info("No file found.")
                return

            logging.info("DIRECT FORWARD STARTED")
            logging.info("NO DOWNLOAD - NO UPLOAD")

            await client.forward_messages(
                entity=DEST_CHANNEL_ID,
                messages=message,
                from_peer=SOURCE_CHANNEL_ID
            )

            logging.info("DIRECT FORWARD SUCCESSFUL")

        except Exception:
            logging.exception("DIRECT FORWARD FAILED")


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
    logging.info("DIRECT FORWARD BOT STARTED!")

    semaphore = asyncio.Semaphore(MAX_PARALLEL_FILES)
    active_tasks = set()

    @client.on(events.NewMessage)
    async def file_handler(event):

        if event.chat_id != SOURCE_CHANNEL_ID:
            return

        if not event.message.file:
            return

        logging.info("SOURCE FILE RECEIVED!")

        task = asyncio.create_task(
            process_file(client, event.message, semaphore)
        )

        active_tasks.add(task)
        task.add_done_callback(active_tasks.discard)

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
