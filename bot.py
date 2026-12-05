
import os
import re
import shutil
import asyncio
import tempfile
import threading
import logging

from flask import Flask
from telethon import TelegramClient, events, types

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

    file_lock = asyncio.Lock()

    client = TelegramClient(
        "username_remover",
        API_ID,
        API_HASH,
        loop=loop,
        connection_retries=10,
        request_retries=10,
        retry_delay=5,
        auto_reconnect=True,
        timeout=60
    )

    async def progress_updater(message, action, current, total, state):
        if not total:
            return

        percent = int(current * 100 / total)

        if percent >= state["last"] + 5 or percent == 100:
            state["last"] = percent

            current_mb = current / (1024 * 1024)
            total_mb = total / (1024 * 1024)

            try:
                await message.edit(
                    f"{action}\n\n"
                    f"📊 Progress: {percent}%\n"
                    f"📦 {current_mb:.1f} MB / {total_mb:.1f} MB"
                )
            except Exception:
                logging.warning("Progress message update failed")

    def make_progress_callback(status, action, state):
        def callback(current, total):
            def schedule():
                asyncio.create_task(
                    progress_updater(
                        status, action, current, total, state
                    )
                )

            loop.call_soon_threadsafe(schedule)

        return callback

    @client.on(events.NewMessage(incoming=True, pattern=r"^/start$"))
    async def start(event):
        await event.reply(
            "👋 Welcome to Username Remover Bot!\n\n"
            "📁 Forward your file here.\n"
            "I will remove @username from its filename.\n\n"
            "✅ Send one file at a time."
        )

    @client.on(events.NewMessage(incoming=True))
    async def remove_username(event):
        media = event.file

        if not media:
            return

        if not media.name:
            await event.reply("❌ File name not found.")
            return

        async with file_lock:
            old_name = os.path.basename(media.name)

            new_name = re.sub(
                r"@[A-Za-z0-9_]+", "", old_name
            )
            new_name = re.sub(r"\s+", " ", new_name)
            new_name = re.sub(r"[_-]{2,}", "_", new_name)
            new_name = new_name.strip(" ._-") or "file"

            folder = tempfile.mkdtemp()
            file_path = os.path.join(folder, new_name)

            status = None

            try:
                status = await event.reply(
                    "⏳ Downloading file...\n\n📊 Progress: 0%"
                )

                download_state = {"last": -5}

                download_progress = make_progress_callback(
                    status,
                    "⏳ Downloading file...",
                    download_state
                )

                logging.info("Downloading: %s", old_name)

                await client.download_media(
                    event.message,
                    file=file_path,
                    progress_callback=download_progress
                )

                if not os.path.exists(file_path):
                    raise RuntimeError("Download failed")

                file_size = os.path.getsize(file_path)

                logging.info(
                    "Download complete: %s bytes",
                    file_size
                )

                uploaded_file = None

                for attempt in range(1, 4):
                    try:
                        await status.edit(
                            f"⬆️ Uploading file... (Attempt {attempt}/3)\n\n"
                            "📊 Progress: 0%\n"
                            f"📦 0 MB / {file_size / (1024 * 1024):.1f} MB"
                        )

                        upload_state = {"last": -5}

                        upload_progress = make_progress_callback(
                            status,
                            "⬆️ Uploading file...",
                            upload_state
                        )

                        logging.info(
                            "Upload attempt %s/3",
                            attempt
                        )

                        uploaded_file = await client.upload_file(
                            file_path,
                            part_size_kb=512,
                            file_name=new_name,
                            use_cache=False,
                            progress_callback=upload_progress
                        )

                        logging.info(
                            "Upload completed successfully"
                        )
                        break

                    except Exception:
                        logging.exception(
                            "Upload attempt %s failed",
                            attempt
                        )

                        if attempt == 3:
                            raise

                        await status.edit(
                            f"⚠️ Upload failed. Retrying...\n"
                            f"Attempt {attempt}/3"
                        )

                        await asyncio.sleep(5)

                await status.edit(
                    "📤 Sending file to Telegram..."
                )

                await client.send_file(
                    event.chat_id,
                    uploaded_file,
                    caption=f"✅ Filename cleaned:\n{new_name}",
                    force_document=True,
                    attributes=[
                        types.DocumentAttributeFilename(new_name)
                    ],
                    mime_type="application/octet-stream"
                )

                await status.edit(
                    "✅ File processed successfully!"
                )

                logging.info(
                    "File processed: %s",
                    new_name
                )

            except Exception:
                logging.exception(
                    "File processing failed"
                )

                try:
                    if status:
                        await status.edit(
                            "❌ File processing failed. Please check Render Logs."
                        )
                    else:
                        await event.reply(
                            "❌ File processing failed."
                        )
                except Exception:
                    pass

            finally:
                shutil.rmtree(
                    folder,
                    ignore_errors=True
                )

    client.start(bot_token=BOT_TOKEN)

    logging.info("Username Remover Bot started")

    client.run_until_disconnected()


if not BOT_TOKEN or not API_ID or not API_HASH:
    raise RuntimeError(
        "BOT_TOKEN, API_ID and API_HASH are required"
    )


threading.Thread(
    target=run_bot,
    daemon=True
).start()
