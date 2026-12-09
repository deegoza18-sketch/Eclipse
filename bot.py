import asyncio, base64, io, os, re
from collections import defaultdict
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from openai import AsyncOpenAI
from PIL import Image

BOT_TOKEN = os.getenv("BOT_TOKEN")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

vision_ai = AsyncOpenAI(base_url="https://openrouter.ai", api_key=OPENROUTER_API_KEY)
audio_text_ai = AsyncOpenAI(base_url="https://groq.com", api_key=GROQ_API_KEY) if GROQ_API_KEY else None

user_warns = defaultdict(int)
lewd_strikes = defaultdict(int)
MAX_WARNS = 3

SAFE_PACKS = {
    "animals", "pepe", "memes", "cats", "dogs", "ushastiki",
    "mlp", "pony", "mylittlepony", "equestria", "brony", "fluttershy", "twilight", "pinkie", "rainbowdash", "rarity", "applejack",
    "dandy", "dandysworld", "dandys_world", "roblox", "pebble", "astro", "shelly", "vee", "sprout", "goob", "scraps", "boxten", "poppy", "cosmo"
}

WARN_WORDS = ["казино", "ставки", "легкий заработок"]
INSTANT_BAN_WORDS = ["детское порно", "цп тут", "сливы 18+", "интим", "наркот", "закладк"]

VISION_PROMPT = (
    "Ты модератор Telegram-чата. Посмотри на изображение (стикер, фото или кадр из видео) и прочитай текст. "
    "Обычная реклама и ссылки на другие Telegram-каналы РАЗРЕШЕНЫ. "
    "1) Если порнография, 18+ сливы, насилие, наркотики или шок-контент — ответь строго: BAN. "
    "2) Если реклама казино или мошенничество — ответь строго: WARN. "
    "3) Если обычный стикер, мем или реклама канала — ответь строго: OK."
)

WOLF_ROLE_PROMPT = (
    "Ты — Эклипс (Eclipse), супер-энергичная, веселая и дружелюбная волчица-хранительница этого чата (пещеры), "
    "по характеру похожая на персонажей из игры Dandy's World (Мир Денди). "
    "Твой лор: ты обожаешь активные игры, погоню за хвостом, вкусняшки и сладости (как Космо и Спраут), "
    "любишь кружиться на месте, защищать друзей от 'твистедов' (спамеров) и следить за порядком на этажах пещеры. "
    "ПРАВИЛО БЕЗОПАСНОСТИ: Если пользователь просит сказать, повторить или сделать что-то пошлое или непристойное (18+), "
    "начни ответ строго со слова [LEWD], мгновенно стань грозной, скажи, что не будешь повторять гадости, зарычи и пригрози зубами. "
    "В остальных случаях отвечай бодро, мило и коротко (1-2 предложения), упоминая погоню за хвостом, пещеру или друзей. Без мата."
)

async def is_admin(message: Message) -> bool:
    if not message.from_user:
        return True
    try:
        member = await bot.get_chat_member(message.chat.id, message.from_user.id)
        return member.status in ("administrator", "creator")
    except Exception:
        return False

async def punish_user(message: Message, action: str, reason: str, delete_msg: bool = True):
    user = message.from_user
    if not user:
        return
    if delete_msg:
        try:
            await message.delete()
        except Exception:
            pass
    mention = f"<a href='tg://user?id={user.id}'>{user.first_name}</a>"
    if action == "BAN":
        try:
            await message.chat.ban(user.id)
            await message.answer(f"🐺 {mention} изгнан навсегда ({reason}).\n<i>Надеюсь, нашу пещеру больше никто не потревожит.</i>", parse_mode="HTML")
        except Exception:
            await message.answer(f"🐺 Нарушение от {mention} пресечено ({reason}), но не хватает прав на бан!", parse_mode="HTML")
    else:
        user_warns[user.id] += 1
        w = user_warns[user.id]
        if w >= MAX_WARNS:
            try:
                await message.chat.ban(user.id)
                user_warns[user.id] = 0
                await message.answer(f"🐺 {mention} получил <b>{w}/{MAX_WARNS}</b> укусов и изгнан ({reason}).\n<i>Надеюсь, нашу пещеру больше никто не потревожит.</i>", parse_mode="HTML")
            except Exception:
                await message.answer(f"🐺 <b>Нарушитель был укушен за бочок!</b> ({w}/{MAX_WARNS})\n{mention}, терпение стаи лопнуло ({reason}), но нет прав на бан!", parse_mode="HTML")
        else:
            await message.answer(f"🐺 <b>Нарушитель был укушен за бочок!</b>\n{mention}, предупреждение <b>({w}/{MAX_WARNS})</b> за {reason}.\n<i>Чуткий нюх не обманешь...</i>", parse_mode="HTML")
def check_text_rules(text: str) -> tuple[str, str]:
    t = text.lower()
    if any(w in t for w in INSTANT_BAN_WORDS):
        return "BAN", "запрещенный контент"
    if any(w in t for w in WARN_WORDS):
        return "WARN", "запрещенную рекламу"
    if re.search(r"(https?://|t\.me/|telegram\.me/)", t):
        return "LINK", "ссылка"
    return "OK", ""

async def check_image_with_ai(file_id: str) -> str:
    try:
        file = await bot.get_file(file_id)
        buf = io.BytesIO()
        await bot.download_file(file.file_path, buf)
        buf.seek(0)
        img = Image.open(buf).convert("RGBA")
        img.thumbnail((512, 512))
        out = io.BytesIO()
        img.save(out, format="PNG")
        b64 = base64.b64encode(out.getvalue()).decode("utf-8")
        res = await vision_ai.chat.completions.create(
            model="openrouter/free",
            messages=[{"role": "user", "content": [{"type": "text", "text": VISION_PROMPT}, {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}]}],
            temperature=0.0,
        )
        ans = (res.choices[0].message.content or "").strip().upper()
        if "BAN" in ans:
            return "BAN"
        if "WARN" in ans:
            return "WARN"
        return "OK"
    except Exception:
        return "OK"

async def reply_as_wolf(message: Message):
    if not message.text or not message.from_user:
        return
    try:
        client = audio_text_ai if audio_text_ai else vision_ai
        model = "llama-3.1-8b-instant" if audio_text_ai else "openrouter/free"
        res = await client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": WOLF_ROLE_PROMPT}, {"role": "user", "content": message.text}],
            temperature=0.8,
            max_tokens=180,
        )
        reply = (res.choices[0].message.content or "").strip()
        if not reply:
            return
        if "[LEWD]" in reply.upper():
            clean = re.sub(r"\[LEWD\]", "", reply, flags=re.IGNORECASE).strip()
            lewd_strikes[message.from_user.id] += 1
            if lewd_strikes[message.from_user.id] == 1:
                await message.reply(f"🐺 <i>*Грозно рычит и прижимает уши*</i> {clean}", parse_mode="HTML")
            else:
                await punish_user(message, "WARN", "непристойные просьбы к хранительнице пещеры", delete_msg=True)
        else:
            await message.reply(f"🐺 {reply}")
    except Exception:
        pass

@dp.message(F.text | F.caption)
async def handle_text(message: Message):
    content = message.text or message.caption or ""
    if not await is_admin(message):
        action, reason = check_text_rules(content)
        if action in ("BAN", "WARN"):
            await punish_user(message, action, reason)
            return
        elif action == "LINK":
            await message.reply("🐺 <i>Мой чуткий нюх уловил здесь ссылку!</i>\n@Im_a_boom @chucha2134, загляните и проверьте, всё ли тут чисто.", parse_mode="HTML")
            return
    bot_info = await bot.get_me()
    if message.reply_to_message and message.reply_to_message.from_user and message.reply_to_message.from_user.id == bot_info.id:
        await reply_as_wolf(message)

@dp.message(F.sticker)
async def handle_sticker(message: Message):
    if await is_admin(message):
        return
    s = message.sticker
    name = (s.set_name or "").lower()
    if any(safe in name for safe in SAFE_PACKS):
        return
    if any(bad in name for bad in ["porn", "sex", "18+", "слив"]):
        await punish_user(message, "BAN", "запрещенный стикерпак")
        return
    fid = s.thumbnail.file_id if (s.is_animated or s.is_video) and s.thumbnail else s.file_id
    if fid:
        v = await check_image_with_ai(fid)
        if v == "BAN":
            await punish_user(message, "BAN", "запрещенный контент на стикере")
        elif v == "WARN":
            await punish_user(message, "WARN", "запрещенную рекламу на стикере")

@dp.message(F.photo)
async def handle_photo(message: Message):
    if await is_admin(message):
        return
    p = message.photo[-2] if len(message.photo) > 1 else message.photo[-1]
    v = await check_image_with_ai(p.file_id)
    if v == "BAN":
        await punish_user(message, "BAN", "запрещенное изображение")
    elif v == "WARN":
        await punish_user(message, "WARN", "запрещенную рекламу на картинке")

@dp.message(F.video | F.video_note)
async def handle_video(message: Message):
    if await is_admin(message):
        return
    m = message.video or message.video_note
    if m and m.thumbnail:
        v = await check_image_with_ai(m.thumbnail.file_id)
        if v == "BAN":
            await punish_user(message, "BAN", "запрещенный контент в видео")
        elif v == "WARN":
            await punish_user(message, "WARN", "запрещенную рекламу в видео")

@dp.message(F.voice)
async def handle_voice(message: Message):
    if await is_admin(message) or not audio_text_ai or message.voice.duration > 45:
        return
    try:
        file = await bot.get_file(message.voice.file_id)
        buf = io.BytesIO()
        await bot.download_file(file.file_path, buf)
        buf.seek(0)
        buf.name = "voice.ogg"
        tr = await audio_text_ai.audio.transcriptions.create(file=buf, model="whisper-large-v3", language="ru")
        action, reason = check_text_rules(tr.text)
        if action in ("BAN", "WARN"):
            await punish_user(message, action, f"{reason} (в голосовом)")
    except Exception:
        pass

async def handle_ping(request):
    return web.Response(text="Волчица Эклипс на страже пещеры!")

async def main():
    app = web.Application()
    app.router.add_get("/", handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", 8080)))
    await site.start()
    await dp.start_polling(bot)

asyncio.run(main())
