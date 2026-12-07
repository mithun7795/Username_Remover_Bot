
import os
import asyncio
import logging
import threading

from flask import Flask
from telethon import TelegramClient, events
from telethon.sessions import StringSession
from telethon.tl.functions.messages import GetMessagesRequest
from telethon.tl.types import InputDocumentFileLocation

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH")
SESSION_STRING = os.getenv("SESSION_STRING")

SOURCE_CHANNEL_ID = int(os.getenv("SOURCE_CHANNEL_ID", "0"))
DEST_CHANNEL_ID = int(os.getenv("DEST_CHANNEL_ID", "0"))

NEW_USERNAME = "@Movies_file_group"

app = Flask(__name__)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

@app.route("/")
def home():
    return "Username Rename Bot is Running!"


async def process_file(client, message):
    try:
        if not message.file:
            return

        old_name = message.file.name or "file"
        extension = os.path.splitext(old_name)[1]
        base = os.path.splitext(old_name)[0]

        import re
        base = re.sub(r'@\w+', '', base).strip()
        new_name = f"{base}_{NEW_USERNAME}{extension}"

        logging.info("FILE RECEIVED: %s", old_name)
        logging.info("NEW NAME: %s", new_name)

        # Telegram direct forwarding preserves original filename.
        # Telethon does not provide a supported no-download
        # method to change the filename of an existing document.
        logging.error(
            "RENAME WITHOUT RE-UPLOAD IS NOT SUPPORTED BY TELEGRAM"
        )

        await client.forward_messages(
            entity=DEST_CHANNEL_ID,
            messages=message,
            from_peer=SOURCE_CHANNEL_ID
        )

        logging.info("DIRECT FORWARD SUCCESSFUL (ORIGINAL NAME)")

    except Exception:
        logging.exception("FILE PROCESSING FAILED")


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
    logging.info("BOT STARTED!")

    @client.on(events.NewMessage)
    async def handler(event):
        if event.chat_id != SOURCE_CHANNEL_ID:
            return

        if event.message.file:
            await process_file(client, event.message)

    logging.info("Waiting for files...")
    await client.run_until_disconnected()


def run_bot():
    try:
        asyncio.run(main())
    except Exception:
        logging.exception("BOT STOPPED!")


if not all([
    API_ID,
    API_HASH,
    SESSION_STRING,
    SOURCE_CHANNEL_ID,
    DEST_CHANNEL_ID
]):
    raise RuntimeError("Required Environment Variables are Missing!")


threading.Thread(target=run_bot, daemon=True).start()
