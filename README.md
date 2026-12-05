# DAIRY X ROSE — Python Telegram Group Bot

A starter group-moderation bot using Aiogram 3 and SQLite.

## Included commands
- `/start`, `/help`
- Welcome message; admin command `/setwelcome`
- Rules: `/setrules`, `/rules`
- Reply-based moderation: `/ban`, `/kick`, `/mute [minutes]`, `/unmute`, `/unban`
- Warning system: `/warn`, `/warns`, `/resetwarns` (3 warnings trigger a ban)
- Custom replies: `/filter keyword | reply`, `/stop keyword`
- Basic anti-flood: more than 6 messages in 8 seconds
- Abuse-word filter: `/abuse on|off`, `/addbadword WORD`, `/delbadword WORD`, `/badwords`
- GIF/sticker filter: `/mediafilter on|off`

## Auto moderation notes
- Abuse-word filter is enabled by default, but the blocked-word list starts empty. Admins add the words they want blocked.
- GIF/sticker filtering is enabled by default and removes **all** GIF animations and stickers from non-admin members. It cannot distinguish a harmless sticker from an inappropriate one. Use `/mediafilter off` to allow them.
- Admins are exempt from automatic moderation.
- The bot needs to be a group administrator with **Delete messages** permission. Ban/mute commands also need the appropriate member restriction permissions.

## Ubuntu VPS setup
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip unzip
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
nano .env
python bot.py
```

Set `BOT_TOKEN` in `.env` using your BotFather token. Keep `.env` private.

This is a starter implementation, not a complete MissRose clone. CAPTCHA, link/media category rules beyond GIF/sticker, advanced image moderation, persistent anti-flood counters, and a web dashboard are not included.
