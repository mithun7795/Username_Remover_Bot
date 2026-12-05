
import os
import re
import telebot

TOKEN = os.getenv("BOT_TOKEN")
bot = telebot.TeleBot(TOKEN)

@bot.message_handler(content_types=["document", "video"])
def remove_username(message):
    media = message.document or message.video
    old_name = media.file_name or "file"

    # Remove any @username from filename
    new_name = re.sub(r'@[A-Za-z0-9_]+', '', old_name)
    new_name = re.sub(r'\s+', ' ', new_name).strip()

    info = bot.get_file(media.file_id)
    data = bot.download_file(info.file_path)

    bot.send_document(
        message.chat.id,
        data,
        visible_file_name=new_name
    )

bot.infinity_polling()
