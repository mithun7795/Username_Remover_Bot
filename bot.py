
import os
import re
import asyncio
import logging
import threading
import tempfile
import shutil

from flask import Flask
from telethon import TelegramClient, events
from telethon.sessions import StringSession

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH")
SESSION_STRING = os.getenv("SESSION_STRING")

SOURCE_CHANNEL_ID = int(os.getenv("SOURCE_CHANNEL_ID", "0"))
DEST_CHANNEL_ID = int(os.getenv("DEST_CHANNEL_ID", "0"))

MAX_PARALLEL_FILES = 1
DOWNLOAD_TIMEOUT = 1800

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

        temp_dir = None

        try:
            if not message.file:
                logging.info("Source message has no file.")
                return

            original_name = message.file.name or "file"
            cleaned_name = clean_filename(original_name)
            file_size = message.file.size or 0

            logging.info("New file detected: %s", original_name)
            logging.info("Cleaned filename: %s", cleaned_name)
            logging.info(
                "File size: %s MB",
                round(file_size / (1024 * 1024), 2)
            )

            temp_dir = tempfile.mkdtemp(
                prefix="username_remover_"
            )

            download_path = os.path.join(
                temp_dir,
                cleaned_name
            )

            last_download_percent = [-1]

            def download_progress(received, total):
                if total:
                    percent = int(received * 100 / total)

                    if (
                        percent >= last_download_percent[0] + 5
                        or percent == 100
                    ):
                        last_download_percent[0] = percent

                        logging.info(
                            "DOWNLOAD PROGRESS: %s%% (%s MB / %s MB)",
                            percent,
                            round(received / (1024 * 1024), 2),
                            round(total / (1024 * 1024), 2)
                        )

            logging.info("DOWNLOADING FILE: %s", cleaned_name)

            downloaded_path = await asyncio.wait_for(
                client.download_media(
                    message,
                    file=download_path,
                    progress_callback=download_progress
                ),
                timeout=DOWNLOAD_TIMEOUT
            )

            if (
                not downloaded_path
                or not os.path.isfile(downloaded_path)
            ):
                raise RuntimeError("File download failed!")

            logging.info("DOWNLOAD COMPLETE: %s", cleaned_name)
            logging.info("UPLOADING CLEANED FILE...")

            last_upload_percent = [-1]

            def upload_progress(sent, total):
                if total:
                    percent = int(sent * 100 / total)

                    if (
                        percent >= last_upload_percent[0] + 5
                        or percent == 100
                    ):
                        last_upload_percent[0] = percent

                        logging.info(
                            "UPLOAD PROGRESS: %s%% (%s MB / %s MB)",
                            percent,
                            round(sent / (1024 * 1024), 2),
                            round(total / (1024 * 1024), 2)
                        )

            uploaded_file = await client.upload_file(
                downloaded_path,
                part_size_mb=512,
                file_name=cleaned_name,
                progress_callback=upload_progress
            )

            await client.send_file(
                entity=DEST_CHANNEL_ID,
                file=uploaded_file,
                caption=clean_caption(message.message),
                force_document=True
            )

            logging.info(
                "CLEAN FILE SENT SUCCESSFULLY: %s",
                cleaned_name
            )

        except asyncio.TimeoutError:
            logging.error(
                "DOWNLOAD TIMEOUT: File did not finish within 30 minutes."
            )

        except Exception:
            logging.exception("FILE PROCESSING FAILED")

        finally:
            if temp_dir and os.path.exists(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)
                logging.info("TEMP FILE CLEANED")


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
    logging.info("USERNAME REMOVER STARTED!")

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
