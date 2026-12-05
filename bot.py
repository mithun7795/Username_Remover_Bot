import os
import re
import telebot

TOKEN = os.getenv("BOT_TOKEN")
bot = telebot.TeleBot(TOKEN)

@bot.message_handler(content_types=["document", "video"])
def remove_username(message):
    media = message.document or message.video
    old_name = media.file_name or "file"

    new_name = re.sub(r"@jjyfry77ru", "", old_name).strip()

    bot.send_message(message.chat.id, f"New filename: {new_name}")

    file_info = bot.get_file(media.file_id)
    downloaded = bot.download_file(file_info.file_path)

    bot.send_document(
        message.chat.id,
        downloaded,
        visible_file_name=new_name
    )

bot.infinity_polling()
