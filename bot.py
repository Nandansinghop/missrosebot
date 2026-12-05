import asyncio
import logging
import os
import time
from collections import defaultdict, deque

import aiosqlite
from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandObject
from aiogram.types import Message, ChatPermissions
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN", "").strip()
OWNER_ID = int(os.getenv("OWNER_ID", "0") or 0)
DB_PATH = os.getenv("DB_PATH", "data/rose.db")

logging.basicConfig(level=logging.INFO)
dp = Dispatcher()
flood = defaultdict(deque)

async def db_init():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""CREATE TABLE IF NOT EXISTS settings(
            chat_id INTEGER PRIMARY KEY, welcome TEXT, rules TEXT)""")
        await db.execute("""CREATE TABLE IF NOT EXISTS warns(
            chat_id INTEGER, user_id INTEGER, count INTEGER DEFAULT 0,
            PRIMARY KEY(chat_id,user_id))""")
        await db.execute("""CREATE TABLE IF NOT EXISTS filters(
            chat_id INTEGER, keyword TEXT, reply TEXT,
            PRIMARY KEY(chat_id,keyword))""")
        await db.execute("""CREATE TABLE IF NOT EXISTS moderation_settings(
            chat_id INTEGER PRIMARY KEY,
            abuse_enabled INTEGER NOT NULL DEFAULT 1,
            media_block_enabled INTEGER NOT NULL DEFAULT 1)""")
        await db.execute("""CREATE TABLE IF NOT EXISTS bad_words(
            chat_id INTEGER, word TEXT,
            PRIMARY KEY(chat_id,word))""")
        await db.commit()

async def get_moderation_settings(chat_id):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO moderation_settings(chat_id) VALUES(?)", (chat_id,))
        cur = await db.execute(
            "SELECT abuse_enabled,media_block_enabled FROM moderation_settings WHERE chat_id=?",
            (chat_id,))
        row = await cur.fetchone()
        await db.commit()
        return bool(row[0]), bool(row[1])

async def set_moderation_setting(chat_id, field, enabled):
    if field not in ("abuse_enabled", "media_block_enabled"):
        return
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO moderation_settings(chat_id) VALUES(?)", (chat_id,))
        await db.execute(f"UPDATE moderation_settings SET {field}=? WHERE chat_id=?",
                         (int(enabled), chat_id))
        await db.commit()

async def get_bad_words(chat_id):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT word FROM bad_words WHERE chat_id=?", (chat_id,))
        return [row[0] for row in await cur.fetchall()]

async def get_settings(chat_id):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT welcome,rules FROM settings WHERE chat_id=?", (chat_id,))
        return await cur.fetchone() or (None, None)

async def set_setting(chat_id, field, value):
    if field not in ("welcome", "rules"):
        return
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO settings(chat_id) VALUES(?)", (chat_id,))
        await db.execute(f"UPDATE settings SET {field}=? WHERE chat_id=?", (value, chat_id))
        await db.commit()

async def is_admin(message: Message):
    if not message.from_user:
        return False
    if OWNER_ID and message.from_user.id == OWNER_ID:
        return True
    try:
        member = await message.bot.get_chat_member(message.chat.id, message.from_user.id)
        return member.status in ("administrator", "creator")
    except Exception:
        return False

async def require_admin(message):
    if not await is_admin(message):
        await message.reply("⛔ यह कमांड केवल ग्रुप एडमिन चला सकते हैं।")
        return False
    return True

def replied_user(message):
    if message.reply_to_message:
        return message.reply_to_message.from_user
    return None

@dp.message(Command("start"))
async def start(message: Message):
    await message.answer(
        "🌹 <b>DAIRY X ROSE</b> में स्वागत है!\\n"
        "मुझे अपने ग्रुप में Admin बनाइए और /help से commands देखें।"
    )

@dp.message(Command("help"))
async def help_command(message: Message):
    await message.answer(
        "<b>🌹 DAIRY X ROSE Commands</b>\\n\\n"
        "<b>Moderation (किसी user के message पर reply करें):</b>\\n"
        "/ban /kick /mute [minutes] /unmute /unban\\n"
        "/warn /warns /resetwarns\\n\\n"
        "<b>Group settings (admin):</b>\\n"
        "/setwelcome TEXT\\n/setrules TEXT\\n/rules\\n"
        "/filter keyword | reply\\n/stop keyword"
    )

@dp.message(Command("setwelcome"))
async def setwelcome(message: Message, command: CommandObject):
    if not await require_admin(message): return
    if not command.args:
        await message.reply("उपयोग: /setwelcome Welcome {name}!")
        return
    await set_setting(message.chat.id, "welcome", command.args)
    await message.reply("✅ Welcome message सेव हो गया।")

@dp.message(Command("setrules"))
async def setrules(message: Message, command: CommandObject):
    if not await require_admin(message): return
    if not command.args:
        await message.reply("उपयोग: /setrules अपने group के नियम लिखें")
        return
    await set_setting(message.chat.id, "rules", command.args)
    await message.reply("✅ Rules सेव हो गए।")

@dp.message(Command("rules"))
async def rules(message: Message):
    _, value = await get_settings(message.chat.id)
    await message.answer(value or "अभी इस group के rules सेट नहीं हैं।")

@dp.message(Command("ban"))
async def ban(message: Message):
    if not await require_admin(message): return
    user = replied_user(message)
    if not user:
        await message.reply("किसी user के message पर reply करके /ban लिखें।"); return
    await message.bot.ban_chat_member(message.chat.id, user.id)
    await message.reply(f"🚫 {user.full_name} को ban कर दिया गया।")

@dp.message(Command("kick"))
async def kick(message: Message):
    if not await require_admin(message): return
    user = replied_user(message)
    if not user:
        await message.reply("किसी user के message पर reply करके /kick लिखें।"); return
    await message.bot.ban_chat_member(message.chat.id, user.id)
    await message.bot.unban_chat_member(message.chat.id, user.id)
    await message.reply(f"👢 {user.full_name} को kick कर दिया गया।")

@dp.message(Command("unban"))
async def unban(message: Message, command: CommandObject):
    if not await require_admin(message): return
    user = replied_user(message)
    user_id = user.id if user else None
    if not user_id and command.args and command.args.strip().isdigit():
        user_id = int(command.args.strip())
    if not user_id:
        await message.reply("Reply करें या /unban USER_ID लिखें।"); return
    await message.bot.unban_chat_member(message.chat.id, user_id, only_if_banned=True)
    await message.reply("✅ User unban हो गया।")

@dp.message(Command("mute"))
async def mute(message: Message, command: CommandObject):
    if not await require_admin(message): return
    user = replied_user(message)
    if not user:
        await message.reply("User के message पर reply करके /mute [minutes] लिखें।"); return
    try:
        minutes = max(1, min(int((command.args or "60").split()[0]), 10080))
    except ValueError:
        minutes = 60
    await message.bot.restrict_chat_member(
        message.chat.id, user.id,
        permissions=ChatPermissions(can_send_messages=False),
        until_date=int(time.time()) + minutes * 60
    )
    await message.reply(f"🔇 {user.full_name} को {minutes} मिनट के लिए mute किया।")

@dp.message(Command("unmute"))
async def unmute(message: Message):
    if not await require_admin(message): return
    user = replied_user(message)
    if not user:
        await message.reply("User के message पर reply करके /unmute लिखें।"); return
    await message.bot.restrict_chat_member(
        message.chat.id, user.id,
        permissions=ChatPermissions(
            can_send_messages=True, can_send_audios=True, can_send_documents=True,
            can_send_photos=True, can_send_videos=True, can_send_video_notes=True,
            can_send_voice_notes=True, can_send_polls=True,
            can_send_other_messages=True, can_add_web_page_previews=True
        )
    )
    await message.reply(f"🔊 {user.full_name} का mute हटा दिया।")

@dp.message(Command("warn"))
async def warn(message: Message):
    if not await require_admin(message): return
    user = replied_user(message)
    if not user:
        await message.reply("User के message पर reply करके /warn लिखें।"); return
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO warns(chat_id,user_id,count) VALUES(?,?,1) "
            "ON CONFLICT(chat_id,user_id) DO UPDATE SET count=count+1",
            (message.chat.id, user.id))
        cur = await db.execute("SELECT count FROM warns WHERE chat_id=? AND user_id=?",
                               (message.chat.id, user.id))
        count = (await cur.fetchone())[0]
        await db.commit()
    await message.reply(f"⚠️ {user.full_name}: {count}/3 warnings")
    if count >= 3:
        await message.bot.ban_chat_member(message.chat.id, user.id)
        await message.reply("🚫 3 warnings पूरी होने पर user ban कर दिया गया।")

@dp.message(Command("warns"))
async def warns(message: Message):
    user = replied_user(message)
    if not user:
        await message.reply("User के message पर reply करके /warns लिखें।"); return
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT count FROM warns WHERE chat_id=? AND user_id=?",
                               (message.chat.id, user.id))
        row = await cur.fetchone()
    await message.reply(f"⚠️ {user.full_name}: {row[0] if row else 0} warning(s)")

@dp.message(Command("resetwarns"))
async def resetwarns(message: Message):
    if not await require_admin(message): return
    user = replied_user(message)
    if not user:
        await message.reply("User के message पर reply करके /resetwarns लिखें।"); return
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM warns WHERE chat_id=? AND user_id=?",
                         (message.chat.id, user.id))
        await db.commit()
    await message.reply("✅ Warnings reset हो गईं।")

@dp.message(Command("filter"))
async def add_filter(message: Message, command: CommandObject):
    if not await require_admin(message): return
    parts = (command.args or "").split("|", 1)
    if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
        await message.reply("उपयोग: /filter keyword | reply"); return
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR REPLACE INTO filters(chat_id,keyword,reply) VALUES(?,?,?)",
                         (message.chat.id, parts[0].strip().lower(), parts[1].strip()))
        await db.commit()
    await message.reply("✅ Filter सेव हो गया।")

@dp.message(Command("stop"))
async def remove_filter(message: Message, command: CommandObject):
    if not await require_admin(message): return
    keyword = (command.args or "").strip().lower()
    if not keyword:
        await message.reply("उपयोग: /stop keyword"); return
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM filters WHERE chat_id=? AND keyword=?",
                         (message.chat.id, keyword))
        await db.commit()
    await message.reply("✅ Filter हटा दिया गया।")

@dp.message(Command("abuse"))
async def abuse_toggle(message: Message, command: CommandObject):
    if not await require_admin(message): return
    value = (command.args or "").strip().lower()
    if value not in ("on", "off"):
        await message.reply("उपयोग: /abuse on या /abuse off")
        return
    await set_moderation_setting(message.chat.id, "abuse_enabled", value == "on")
    await message.reply("✅ Abuse word filter " + ("चालू" if value == "on" else "बंद") + " कर दिया गया।")

@dp.message(Command("mediafilter"))
async def media_filter_toggle(message: Message, command: CommandObject):
    if not await require_admin(message): return
    value = (command.args or "").strip().lower()
    if value not in ("on", "off"):
        await message.reply("उपयोग: /mediafilter on या /mediafilter off\nON करने पर सभी GIF और stickers delete होंगे।")
        return
    await set_moderation_setting(message.chat.id, "media_block_enabled", value == "on")
    await message.reply("✅ GIF/Sticker filter " + ("चालू" if value == "on" else "बंद") + " कर दिया गया।")

@dp.message(Command("addbadword"))
async def add_bad_word(message: Message, command: CommandObject):
    if not await require_admin(message): return
    word = (command.args or "").strip().casefold()
    if not word or len(word) > 80:
        await message.reply("उपयोग: /addbadword गलत शब्द")
        return
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO bad_words(chat_id,word) VALUES(?,?)",
                         (message.chat.id, word))
        await db.commit()
    await message.reply("✅ Blocked word add हो गया।")

@dp.message(Command("delbadword"))
async def del_bad_word(message: Message, command: CommandObject):
    if not await require_admin(message): return
    word = (command.args or "").strip().casefold()
    if not word:
        await message.reply("उपयोग: /delbadword शब्द")
        return
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM bad_words WHERE chat_id=? AND word=?",
                         (message.chat.id, word))
        await db.commit()
    await message.reply("✅ Blocked word हटा दिया गया।")

@dp.message(Command("badwords"))
async def list_bad_words(message: Message):
    if not await require_admin(message): return
    words = await get_bad_words(message.chat.id)
    await message.reply("🚫 Blocked words: " + (", ".join(words) if words else "अभी कोई शब्द add नहीं है।"))

@dp.message(F.new_chat_members)
async def welcome(message: Message):
    welcome_text, _ = await get_settings(message.chat.id)
    for member in message.new_chat_members:
        if member.is_bot: continue
        template = welcome_text or "👋 Welcome {name} to {chat}!"
        await message.answer(template.replace("{name}", member.full_name)
                             .replace("{chat}", message.chat.title or "our group"))

@dp.message()
async def filters_antiflood_and_moderation(message: Message):
    if not message.from_user or message.from_user.is_bot:
        return
    if message.text and message.text.startswith("/"):
        return

    # Admins are exempt from automatic moderation.
    if await is_admin(message):
        return

    abuse_enabled, media_block_enabled = await get_moderation_settings(message.chat.id)

    # Telegram does not provide a reliable way for this bot to judge image/sticker content.
    # Therefore, when enabled, all GIF animations and stickers are removed.
    if media_block_enabled and (message.animation or message.sticker):
        try:
            await message.delete()
        except Exception:
            logging.exception("Could not delete GIF/sticker in chat %s", message.chat.id)
        return

    if abuse_enabled and message.text:
        body = message.text.casefold()
        bad_words = await get_bad_words(message.chat.id)
        matched = next((word for word in bad_words if word and word in body), None)
        if matched:
            try:
                await message.delete()
            except Exception:
                logging.exception("Could not delete abusive message in chat %s", message.chat.id)
            return

    # Existing basic anti-flood protection.
    key = (message.chat.id, message.from_user.id)
    now = time.monotonic()
    q = flood[key]
    q.append(now)
    while q and now - q[0] > 8:
        q.popleft()
    if len(q) > 6:
        try:
            await message.delete()
            await message.answer(f"🚦 {message.from_user.full_name}, कृपया धीरे message भेजें।")
        except Exception:
            pass
        return

    if message.text:
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute("SELECT keyword,reply FROM filters WHERE chat_id=?",
                                   (message.chat.id,))
            rows = await cur.fetchall()
        body = message.text.casefold()
        for keyword, reply in rows:
            if keyword in body:
                await message.reply(reply)
                break

async def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN .env में सेट नहीं है।")
    await db_init()
    bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    me = await bot.get_me()
    logging.info("DAIRY X ROSE started as @%s", me.username)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
