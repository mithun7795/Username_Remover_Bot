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
            new_name = re.sub(r"@[A-Za-z0-9_]+", "", old_name)
            new_name = re.sub(r"\s+", " ", new_name)
            new_name = re.sub(r"[_-]{2,}", "_", new_name)
            new_name = new_name.strip(" ._-") or "file"

            folder = tempfile.mkdtemp()
            file_path = os.path.join(folder, new_name)

            try:
                status = await event.reply(
                    "⏳ Downloading file...\n\n📊 Progress: 0%"
                )

                download_state = {"last": -5}

                def download_progress(current, total):
                    loop.call_soon_threadsafe(
                        asyncio.create_task,
                        progress_updater(
                            status,
                            "⏳ Downloading file...",
                            current,
                            total,
                            download_state
                        )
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
                logging.info("Download complete: %s bytes", file_size)

                await status.edit(
                    "✅ Download complete!\n\n"
                    "⬆️ Uploading file...\n\n"
                    "📊 Progress: 0%"
                )

                upload_state = {"last": -5}

                def upload_progress(current, total):
                    loop.call_soon_threadsafe(
                        asyncio.create_task,
                        progress_updater(
                            status,
                            "⬆️ Uploading file...",
                            current,
                            total,
                            upload_state
                        )
                    )

                # One send attempt only: automatic retry after an ambiguous
                # network failure could create duplicate files in the chat.
                await client.send_file(
                    event.chat_id,
                    file_path,
                    caption=f"✅ Filename cleaned:\n{new_name}",
                    force_document=True,
                    attributes=[
                        types.DocumentAttributeFilename(new_name)
                    ],
                    mime_type="application/octet-stream",
                    part_size_kb=512,
                    progress_callback=upload_progress
                )

                await status.edit("✅ File processed successfully!")
                logging.info("File processed: %s", new_name)

            except Exception:
                logging.exception("File processing failed")
                try:
                    await status.edit(
                        "❌ File processing failed. Please check Render Logs."
                    )
                except Exception:
                    await event.reply(
                        "❌ File processing failed. Please check Render Logs."
                    )

            finally:
                shutil.rmtree(folder, ignore_errors=True)

    client.start(bot_token=BOT_TOKEN)
    logging.info("Username Remover Bot started")
    client.run_until_disconnected()


if not BOT_TOKEN or not API_ID or not API_HASH:
    raise RuntimeError("BOT_TOKEN, API_ID and API_HASH are required")


threading.Thread(target=run_bot, daemon=True).start()
