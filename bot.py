import asyncio, base64, io, os, re, json
from collections import defaultdict
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, BufferedInputFile, ChatMemberUpdated, BotCommand
from aiogram.filters import ChatMemberUpdatedFilter, IS_MEMBER, IS_NOT_MEMBER
from openai import AsyncOpenAI
from PIL import Image

import database as db
import features as feat

BOT_TOKEN = os.getenv("BOT_TOKEN")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

vision_ai = AsyncOpenAI(base_url="https://openrouter.ai/api/v1", api_key=OPENROUTER_API_KEY)
audio_text_ai = AsyncOpenAI(base_url="https://api.groq.com/openai/v1", api_key=GROQ_API_KEY) if GROQ_API_KEY else None

lewd_strikes = defaultdict(int)
insult_strikes = defaultdict(int)
waiting_custom_warns = set()

SAFE_PACKS = {
    "animals", "pepe", "memes", "cats", "dogs", "ushastiki",
    "mlp", "pony", "mylittlepony", "equestria", "brony", "fluttershy", "twilight", "pinkie", "rainbowdash", "rarity", "applejack",
    "dandy", "dandysworld", "dandys_world", "roblox", "pebble", "astro", "shelly", "vee", "sprout", "goob", "scraps", "boxten", "poppy", "cosmo"
}

WARN_WORDS = ["казино", "ставки", "легкий заработок"]
INSTANT_BAN_WORDS = ["детское порно", "цп тут", "сливы 18+", "интим", "наркот", "закладк"]
LEWD_AND_BAD_WORDS = ["порно", "секс", "18+", "хентай", "эротик", "сигарет", "курить", "алкоголь", "водк", "пиво", "вино", "трах", "член", "сиськ", "жоп", "минет", "расчлен", "кровь", "убий", "труп"]
INSULT_WORDS = ["дура", "тупая", "глупая", "идиотка", "псина", "шавка", "тварь", "бесишь", "уродка", "отстой", "мусор", "бот тупой", "волчица тупая"]

IGNORE_WORDS = ["йодный единый база"]

VISION_PROMPT = (
    "Ты модератор Telegram-чата. Посмотри на изображение и прочитай текст. "
    "Обычная реклама и ссылки на другие Telegram-каналы РАЗРЕШЕНЫ. "
    "1) Если порнография, 18+ сливы, насилие, наркотики или шок-контент — ответь строго: BAN. "
    "2) Если реклама казино или мошенничество — ответь строго: WARN. "
    "3) Если обычный стикер, мем или реклама канала — ответь строго: OK."
)

WOLF_ROLE_PROMPT = (
    "Ты — Эклипс (Eclipse), супер-энергичная, веселая и дружелюбная волчица-хранительница этого чата (пещеры). "
    "КАТЕГОРИЧЕСКИЙ ЗАПРЕТ: Ты НЕ генерируешь и НЕ описываешь контент 18+, порнографию, расчлененку, насилие, шок-контент. "
    "Если пользователь просит такое — начни ответ строго со слова [LEWD], стань грозной и скажи, что не будешь это делать, пригрози предупреждением. "
    "В остальных случаях отвечай бодро, мило, коротко (1-2 предложения) и без мата. "
    "Если пишут бессмыслицу — шути и удивляйся."
)

async def set_commands(bot: Bot):
    commands = [
        BotCommand(command="start", description="🐺 Запустить Эклипс"),
        BotCommand(command="eclipse", description="⚙️ Настройки бота"),
        BotCommand(command="me", description="📜 Мой профиль и семья"),
        BotCommand(command="reg", description="✅ Участвовать в созыве"),
        BotCommand(command="anreg", description="❌ Выйти из созыва"),
        BotCommand(command="flirt", description="💖 Вкл/выкл флирт-RP"),
        BotCommand(command="child", description="👶 Усыновить/удочерить ребёнка"),
        BotCommand(command="pronouns", description="🗣 Изменить местоимения (до 4)"),
        BotCommand(command="help", description="🆘 Помощь по командам"),
    ]
    await bot.set_my_commands(commands)

def parse_duration(text: str) -> int | None:
    t = text.lower()
    if "навсегда" in t:
        return None
    m = re.search(r"(\d+)\s*(дн|день|дня|дней|час|мин)", t)
    if m:
        val = int(m.group(1))
        unit = m.group(2)
        if unit.startswith("д"): return val * 86400
        if unit.startswith("ч"): return val * 3600
        if unit.startswith("м"): return val * 60
    return 604800

async def punish_user(message: Message, action: str, reason: str, delete_msg: bool = True, duration_sec: int | None = 604800, target_user=None):
    user = target_user or message.from_user
    if not user:
        return
    chat_id = message.chat.id
    settings = await db.get_chat_settings(chat_id)
    max_w = settings["max_warns"]

    if delete_msg:
        try: await message.delete()
        except Exception: pass

    mention = f"<a href='tg://user?id={user.id}'>{user.first_name}</a>"
    await db.track_user(user.id, chat_id, user.username, user.first_name, inc_msg=False, toxic_delta=15)

    if action == "BAN":
        try:
            await message.chat.ban(user.id)
            await message.answer(f"🐺 {mention} изгнан навсегда ({reason}).\n<i>Туда ему и дорога, нашу пещеру больше никто не потревожит!</i>", parse_mode="HTML")
        except Exception:
            await message.answer(f"🐺 Нарушение от {mention} пресечено ({reason}), но у меня нет прав на бан!", parse_mode="HTML")
    else:
        w = await db.add_warn(user.id, chat_id, reason, duration_sec)
        if max_w > 0 and w >= max_w:
            try:
                await message.chat.ban(user.id)
                await db.clear_warns(user.id, chat_id)
                await message.answer(f"🐺 {mention} собрал <b>{w}/{max_w}</b> варнов и изгнан ({reason})!\n<i>Моё терпение лопнуло, скатертью дорожка!</i>", parse_mode="HTML")
            except Exception:
                await message.answer(f"🐺 <b>Нарушитель укушен за бочок!</b> ({w}/{max_w})\n{mention}, пора на выход ({reason}), но не хватает прав на бан!", parse_mode="HTML")
        else:
            max_str = "∞" if max_w == 0 else str(max_w)
            dur_txt = "навсегда" if duration_sec is None else f"на {max(1, duration_sec // 86400)} дн."
            await message.answer(f"🐺 <b>Нарушитель укушен за бочок!</b>\n{mention}, тебе выдан варн <b>({w}/{max_str})</b> {dur_txt} за {reason}.\n<i>Веди себя хорошо, иначе вылетишь из пещеры!</i>", parse_mode="HTML")

async def resolve_target(message: Message, args_text: str):
    if message.reply_to_message and message.reply_to_message.from_user:
        u = message.reply_to_message.from_user
        await db.track_user(u.id, message.chat.id, u.username, u.first_name, inc_msg=False)
        return u.id, u.first_name, u.username
    m = re.search(r"@([a-zA-Z0-9_]{3,})", args_text)
    if m:
        uname = m.group(1)
        bot_me = await bot.get_me()
        if uname.lower() == bot_me.username.lower():
            return bot_me.id, "Эклипс", bot_me.username
        found = await db.find_user_by_username(uname, message.chat.id)
        if found:
            return found["user_id"], found["first_name"], found["username"]
    return None, None, None

def build_settings_kb(settings: dict) -> InlineKeyboardMarkup:
    ai_st = "✅ Вкл" if settings["allow_ai_reply"] else "❌ Выкл"
    img_st = "✅ Вкл" if settings["allow_img_gen"] else "❌ Выкл"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🌐 Язык: {settings['lang'].upper()}", callback_data="set_lang")],
        [InlineKeyboardButton(text=f"💬 Ответы участникам: {ai_st}", callback_data="toggle_ai")],
        [InlineKeyboardButton(text=f"🎨 Генерация картинок: {img_st}", callback_data="toggle_img")],
        [InlineKeyboardButton(text="⚖️ Настройки наказаний", callback_data="punish_menu")]
    ])

@dp.chat_member(ChatMemberUpdatedFilter(IS_NOT_MEMBER >> IS_MEMBER))
async def on_user_join(event: ChatMemberUpdated):
    u = event.new_chat_member.user
    if u.is_bot:
        return
    await db.track_user(u.id, event.chat.id, u.username, u.first_name, inc_msg=False)
    u_data = await db.get_user(u.id, event.chat.id)
    em = u_data["emoji"] if u_data else "🐾"
    await event.answer(f"🐺 <i>*Радостно виляет хвостом*</i> Привет, <b>{u.first_name}</b>! Добро пожаловать в нашу пещеру! Твой личный смайлик: {em}", parse_mode="HTML")

@dp.chat_member(ChatMemberUpdatedFilter(IS_MEMBER >> IS_NOT_MEMBER))
async def on_user_leave(event: ChatMemberUpdated):
    u = event.old_chat_member.user
    if u.is_bot:
        return
    await db.remove_user_from_chat(u.id, event.chat.id)
    status = event.new_chat_member.status
    if status == "kicked":
        await event.answer(f"🐺 <b>{u.first_name}</b> получил бан! Честно говоря, он мне с самого начала не нравился... 🐾", parse_mode="HTML")
    else:
        await event.answer(f"🐺 <b>{u.first_name}</b> покинул(а) нашу пещеру. Пока-пока, удачи в пути! 👋", parse_mode="HTML")

@dp.callback_query(F.data.startswith("rel_"))
async def handle_relation_cb(cb: CallbackQuery):
    _, rtype, ans, from_id, to_id = cb.data.split("_")
    from_id, to_id = int(from_id), int(to_id)
    if cb.from_user.id != to_id:
        await cb.answer("Это предложение адресовано не тебе! 🐾", show_alert=True)
        return
    chat_id = cb.message.chat.id
    u_from = await db.get_user(from_id, chat_id)
    u_to = await db.get_user(to_id, chat_id)
    name_from = u_from["first_name"] if u_from else "Участник"
    name_to = u_to["first_name"] if u_to else cb.from_user.first_name

    if ans == "no":
        word = "бракосочетание" if rtype == "marry" else "предложение встречаться"
        await cb.message.edit_text(f"💔 <b>{name_to}</b> ответил(а) отказом. Увы, {word} не состоялось...", parse_mode="HTML")
    else:
        if rtype == "marry":
            await db.set_user_field(from_id, chat_id, "spouse_id", to_id)
            await db.set_user_field(to_id, chat_id, "spouse_id", from_id)
            await cb.message.edit_text(f"💍✨ <b>Поздравляем!</b> Теперь <b>{name_from}</b> и <b>{name_to}</b> официально в браке! Горько! 🐺🎉", parse_mode="HTML")
        else:
            await db.set_user_field(from_id, chat_id, "partner_id", to_id)
            await db.set_user_field(to_id, chat_id, "partner_id", from_id)
            await cb.message.edit_text(f"💕 <b>Ура!</b> Теперь <b>{name_from}</b> и <b>{name_to}</b> официально пара! 🐾💖", parse_mode="HTML")
    await cb.answer()

@dp.callback_query(F.data.in_(["set_lang", "toggle_ai", "toggle_img", "punish_menu", "back_settings", "warns_custom"]) | F.data.startswith("set_w_"))
async def handle_settings_cb(cb: CallbackQuery):
    chat_id = cb.message.chat.id
    member = await bot.get_chat_member(chat_id, cb.from_user.id)
    if member.status not in ("administrator", "creator"):
        await cb.answer("Настройки доступны только вожакам (админам) чата! 🐺", show_alert=True)
        return

    s = await db.get_chat_settings(chat_id)
    if cb.data == "set_lang":
        langs = ["ru", "en", "uk", "kz"]
        nxt = langs[(langs.index(s["lang"]) + 1) % len(langs)] if s["lang"] in langs else "ru"
        await db.update_chat_setting(chat_id, "lang", nxt)
    elif cb.data == "toggle_ai":
        await db.update_chat_setting(chat_id, "allow_ai_reply", 0 if s["allow_ai_reply"] else 1)
    elif cb.data == "toggle_img":
        await db.update_chat_setting(chat_id, "allow_img_gen", 0 if s["allow_img_gen"] else 1)
    elif cb.data == "punish_menu":
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=str(i), callback_data=f"set_w_{i}") for i in range(1, 6)],
            [InlineKeyboardButton(text="✏️ Своё число", callback_data="warns_custom"),
             InlineKeyboardButton(text="♾ Бесконечно", callback_data="set_w_0")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_settings")]
        ])
        cur_w = "Бесконечно" if s["max_warns"] == 0 else s["max_warns"]
        await cb.message.edit_text(f"⚖️ <b>Настройки наказаний</b>\nТекущее количество варнов до бана: <b>{cur_w}</b>", reply_markup=kb, parse_mode="HTML")
        await cb.answer()
        return
    elif cb.data.startswith("set_w_"):
        val = int(cb.data.split("_")[-1])
        await db.update_chat_setting(chat_id, "max_warns", val)
    elif cb.data == "warns_custom":
        waiting_custom_warns.add((chat_id, cb.from_user.id))
        await cb.message.answer("🐺 Напиши в чат число варнов до бана (например: <code>7</code>):", parse_mode="HTML")
        await cb.answer()
        return

    s = await db.get_chat_settings(chat_id)
    await cb.message.edit_text("⚙️ <b>Настройки волчицы Эклипс:</b>", reply_markup=build_settings_kb(s), parse_mode="HTML")
    await cb.answer()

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
        if "BAN" in ans: return "BAN"
        if "WARN" in ans: return "WARN"
        return "OK"
    except Exception:
        return "OK"

async def process_wolf_request(message: Message, text: str, settings: dict):
    t_low = text.lower()
    
    if any(w in t_low for w in IGNORE_WORDS):
        return

    m_weather = re.search(r"погод[а-я]*\s*(?:в|во)?\s*([а-яА-ЯёЁa-zA-Z\-\s]+)", t_low)
    if m_weather:
        city_raw = m_weather.group(1).strip()
        city = city_raw.split()[0] if city_raw else ""
        if not city or city in ["пожалуйста", "мне", "на", "завтра", "сегодня"]:
            await message.reply("🐺 Гав! А в каком городе погоду посмотреть? Напиши, например: <i>Эклипс, погода Москва</i>", parse_mode="HTML")
            return
        ans = await feat.get_weekly_weather(city)
        await message.reply(ans, parse_mode="HTML")
        return

    if any(w in t_low for w in ["нарисуй", "сгенерируй", "картинку", "арт "]):
        if not settings["allow_img_gen"]:
            await message.reply("🐺 Вожаки чата временно запретили мне рисовать картинки!")
            return
        if any(bad in t_low for bad in LEWD_AND_BAD_WORDS + INSTANT_BAN_WORDS):
            await message.reply("🐺 <i>*Грозно рычит*</i> Я не рисую пошлости, насилие и гадости! Ещё раз попросишь — укушу!", parse_mode="HTML")
            return
        prompt = re.sub(r"(@\w+|эклипс\s*бот|эклипс|волчица|нарисуй|сгенерируй|картинку|арт)", "", text, flags=re.IGNORECASE).strip()
        if prompt:
            wait_msg = await message.reply("🎨 <i>*Взяла кисточку в лапки и рисую...*</i>", parse_mode="HTML")
            img_bytes = await feat.generate_ai_image(prompt)
            await wait_msg.delete()
            if img_bytes:
                await message.reply_photo(BufferedInputFile(img_bytes, filename="art.png"), caption=f"🐺 Вот твой рисунок: <i>{prompt}</i>", parse_mode="HTML")
            else:
                await message.reply("🐺 Упс, краски пролились! Попробуй другой запрос.")
            return

    if any(w in t_low for w in ["найди", "поищи", "рецепт", "видео", "ютуб", "youtube", "как приготовить"]):
        if any(bad in t_low for bad in INSTANT_BAN_WORDS):
            await punish_user(message, "WARN", "запрос запрещённого 18+ контента")
            return
        clean_q = re.sub(r"(@\w+|эклипс\s*бот|эклипс|волчица|найди|поищи|видео|на ютубе|в ютубе)", "", text, flags=re.IGNORECASE).strip()
        if clean_q:
            ans = await feat.search_youtube_top(clean_q)
            await message.reply(ans, parse_mode="HTML")
            return

    if not settings["allow_ai_reply"]:
        return
    try:
        client = audio_text_ai if audio_text_ai else vision_ai
        model = "llama-3.1-8b-instant" if audio_text_ai else "openrouter/free"
        lang_hint = f" Отвечай на языке: {settings['lang']}."
        res = await client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": WOLF_ROLE_PROMPT + lang_hint}, {"role": "user", "content": text}],
            temperature=0.8,
            max_tokens=150,
        )
        reply = (res.choices[0].message.content or "").strip()
        if not reply:
            return
        if "[LEWD]" in reply.upper():
            clean = re.sub(r"\[LEWD\]", "", reply, flags=re.IGNORECASE).strip()
            lewd_strikes[message.from_user.id] += 1
            if lewd_strikes[message.from_user.id] == 1:
                await message.reply(f"🐺 <i>*Грозно рычит и скалит зубы*</i> {clean}", parse_mode="HTML")
            else:
                await punish_user(message, "WARN", "пошлые или непристойные просьбы")
        else:
            await message.reply(f"🐺 {reply}")
    except Exception as e:
        await message.reply(f"🐺 Ошибка ИИ: <code>{str(e)[:120]}</code>", parse_mode="HTML")

@dp.message(F.text | F.caption)
async def handle_text(message: Message):
    if not message.from_user or message.from_user.is_bot:
        return
    content = (message.text or message.caption or "").strip()
    t_low = content.lower()
    chat_id = message.chat.id
    user = message.from_user

    if (chat_id, user.id) in waiting_custom_warns and content.isdigit():
        waiting_custom_warns.remove((chat_id, user.id))
        val = int(content)
        await db.update_chat_setting(chat_id, "max_warns", val)
        s = await db.get_chat_settings(chat_id)
        await message.reply(f"🐺 Лимит варнов установлен на: <b>{val if val > 0 else 'Бесконечно'}</b>", reply_markup=build_settings_kb(s), parse_mode="HTML")
        return

    await db.track_user(user.id, chat_id, user.username, user.first_name, inc_msg=True)
    settings = await db.get_chat_settings(chat_id)
    bot_info = await bot.get_me()

    if any(w in t_low for w in INSTANT_BAN_WORDS):
        await punish_user(message, "BAN", "запрещенный контент")
        return
    if any(w in t_low for w in WARN_WORDS):
        await punish_user(message, "WARN", "запрещенную рекламу")
        return
    if t_low in ("/start", "/eclipse", f"/start@{bot_info.username.lower()}", f"/eclipse@{bot_info.username.lower()}"):
        await message.reply("🐺 <i>*Радостно виляет хвостом и кружится на месте*</i>\nГав! Я Эклипс, хранительница этой пещеры! Слежу за порядком, знаю более 100 RP-команд, зову стаю по <code>/калл</code>, показываю профиль по <code>Кто я?</code> и ни одного твистеда сюда не пропущу!", parse_mode="HTML")
        return
    if content == f"@{bot_info.username}":
        await message.reply("⚙️ <b>Настройки волчицы Эклипс:</b>", reply_markup=build_settings_kb(settings), parse_mode="HTML")
        return

    if t_low.startswith(("/эмодзи ", "эмодзи ")):
        raw_em = content.split(" ", 1)[1].strip()
        em_token = raw_em.split()[0]
        if len(em_token) > 8 or em_token.isalnum():
            await message.reply("🐺 Пришли один обычный смайлик или флаг с клавиатуры (например: <code>/эмодзи 🇷🇺</code>)!", parse_mode="HTML")
            return
        ok = await db.try_set_emoji(user.id, chat_id, em_token)
        if ok:
            await message.reply(f"🐺 Отлично! Твой новый личный смайлик в стае: {em_token}")
        else:
            await message.reply(f"🐺 Смайлик {em_token} уже занят другим участником этой группы! Выбери другой.")
        return

    # --- СМЕНА МЕСТОИМЕНИЙ ---
    if t_low.startswith(("/местоимения", "/pronouns")):
        raw_p = re.sub(r"^(/местоимения|/pronouns)\s*", "", content, flags=re.IGNORECASE).strip()
        if not raw_p:
            await message.reply("🐺 Напиши до 4 местоимений через запятую или пробел. Например: <code>/местоимения она/её, стул/стола</code>", parse_mode="HTML")
            return
        
        p_list = [p.strip() for p in re.split(r"[, /]+", raw_p) if p.strip()]
        
        if len(p_list) > 4:
            await message.reply("🐺 Ой, многовато! Можно выбрать максимум 4 местоимения. 🐾")
            return
            
        pronouns_str = ", ".join(p_list)
        await db.set_user_field(user.id, chat_id, "pronouns", pronouns_str)
        await message.reply(f"🐺 Отлично! В профиле теперь будут указаны местоимения: <b>{pronouns_str}</b>", parse_mode="HTML")
        return

    if t_low in ("/анрег", "анрег"):
        await db.set_user_field(user.id, chat_id, "in_call", 0)
        await message.reply("🐺 Хорошо, я исключила тебя из общего созыва стаи! Вернуться можно командой <code>/рег</code>.", parse_mode="HTML")
        return
    if t_low in ("/рег", "рег"):
        await db.set_user_field(user.id, chat_id, "in_call", 1)
        await message.reply("🐺 С возвращением! Теперь ты снова участвуешь в общем созыве стаи! 🐾")
        return

    # --- СОЗЫВ СТАИ (С ПРОВЕРКОЙ ПРАВ) ---
    if t_low.startswith(("/калл", "калл", "/созвать", "созвать")):
        # 1. Проверяем, кто вызвал бота
        member = await bot.get_chat_member(chat_id, user.id)
        is_admin = member.status in ("administrator", "creator")

        # 2. Определяем тип созыва
        is_admin_call = any(w in t_low for w in ["админ", "вожаков", "вожаки"])
        is_user_call = any(w in t_low for w in ["участник", "участников", "стаю"])
        
        # Если человек не админ и просит созыв всех или участников — отказ
        if not is_admin and not is_admin_call:
            await message.reply("🐺 Рык! Ты не вожак, чтобы созывать всех или участников. Ты можешь только позвать админов!")
            return

        if is_admin_call:
            # Собираем только админов
            admins = await bot.get_chat_administrators(chat_id)
            links = []
            for adm in admins:
                a_user = adm.user
                if not a_user.is_bot:
                    # Берем смайлик из базы, если он есть
                    u_data = await db.get_user(a_user.id, chat_id)
                    em = u_data["emoji"] if u_data else "🛡"
                    links.append(f"<a href='tg://user?id={a_user.id}'>{em}</a>")
            
            if not links:
                await message.reply("🐺 В пещере нет админов, чтобы их созывать!")
                return
            
            for idx in range(0, len(links), 50):
                part = " ".join(links[idx:idx + 50])
                header = "🐺 <b>Созыв вожаков стаи!</b>\n\n" if idx == 0 else ""
                await message.answer(f"{header}{part}", parse_mode="HTML")
            return

        elif is_user_call:
            # Собираем только участников (исключаем админов)
            admins = await bot.get_chat_administrators(chat_id)
            admin_ids = {adm.user.id for adm in admins if not adm.user.is_bot}
            
            members = await db.get_call_members(chat_id)
            links = []
            for m in members:
                if m["user_id"] not in admin_ids:
                    links.append(f"<a href='tg://user?id={m['user_id']}'>{m['emoji'] or '🐾'}</a>")

            if not links:
                await message.reply("🐺 В пещере нет участников, чтобы их созывать!")
                return

            for idx in range(0, len(links), 50):
                part = " ".join(links[idx:idx + 50])
                header = "🐺 <b>Созыв стаи (участники)!</b>\n\n" if idx == 0 else ""
                await message.answer(f"{header}{part}", parse_mode="HTML")
            return

        else:
            # Общий созыв (всех)
            members = await db.get_call_members(chat_id)
            if not members:
                await message.reply("🐺 В пещере пока никого нет для созыва!")
                return
            links = [f"<a href='tg://user?id={m['user_id']}'>{m['emoji'] or '🐾'}</a>" for m in members]
            for idx in range(0, len(links), 50):
                part = " ".join(links[idx:idx + 50])
                header = "🐺 <b>Общий сбор стаи!</b>\n\n" if idx == 0 else ""
                await message.answer(f"{header}{part}", parse_mode="HTML")
            return

    if t_low in ("кто я", "кто я?", "/me", "профиль"):
        u_data = await db.get_user(user.id, chat_id)
        if not u_data:
            await message.reply("🐺 Я тебя ещё не знаю! Напиши что-нибудь в чат, чтобы я запомнила.")
            return
        
        p_data = await db.get_user(u_data["partner_id"], chat_id) if u_data.get("partner_id") else None
        s_data = await db.get_user(u_data["spouse_id"], chat_id) if u_data.get("spouse_id") else None
        
        try:
            children = await db.get_children(user.id, chat_id)
        except AttributeError:
            children = []
            
        w_cnt = await db.get_active_warns_count(user.id, chat_id)
        
        profile_text = f"📜 <b>Профиль: {u_data['first_name']}</b>\n"
        profile_text += f"🆔 ID: <code>{user.id}</code>\n"
        profile_text += f"🏷 Ник: {u_data.get('nickname') or 'Не задан'}\n"
        profile_text += f"🗣 Местоимения: {u_data.get('pronouns') or 'Не указаны'}\n\n"
        
        profile_text += "👨‍❤️‍👨 <b>Отношения:</b>\n"
        profile_text += f"• Пара: {p_data['first_name'] if p_data else 'Нет'}\n"
        profile_text += f"• Брак: {s_data['first_name'] if s_data else 'Нет'}\n"
        
        profile_text += "\n👶 <b>Дети:</b>\n"
        if children:
            for child in children:
                profile_text += f"• {child['child_name']} ({child['child_type']})\n"
        else:
            profile_text += "• Пока нет\n"
            
        profile_text += f"\n⚠️ <b>Варны:</b> {w_cnt}"

        try:
            card = await feat.generate_profile_card(u_data, p_data["first_name"] if p_data else None, s_data["first_name"] if s_data else None, w_cnt, settings["max_warns"])
            await message.reply_photo(BufferedInputFile(card.read(), filename="profile.png"), caption=profile_text, parse_mode="HTML")
        except Exception:
            await message.reply(profile_text, parse_mode="HTML")
        return

    if t_low.startswith(("/ребенок", "/усыновить", "/удочерить", "/child")):
        if not message.reply_to_message or not message.reply_to_message.from_user:
            await message.reply("🐺 Чтобы усыновить/удочерить, ответь на сообщение этого пользователя командой <code>/ребенок</code>!", parse_mode="HTML")
            return
            
        target = message.reply_to_message.from_user
        if target.id == user.id:
            await message.reply("🐺 Ты не можешь усыновить самого себя! Это странно. 🐾")
            return
        if target.is_bot:
            await message.reply("🐺 Я не разрешаю усыновлять ботов! 🐾")
            return

        action_type = "сын" if "усыновить" in t_low or "/ребенок" in t_low else "дочь"
        
        try:
            success = await db.add_child(user.id, target.id, chat_id, action_type, target.first_name)
            if success:
                await message.reply(f"👶 <b>Поздравляем!</b> Теперь <b>{target.first_name}</b> — твой(я) {action_type}!\nНе забудь воспитать его(её) как следует! 🐺", parse_mode="HTML")
            else:
                await message.reply("🐺 Не удалось усыновить. Возможно, у тебя уже максимум детей (10).")
        except AttributeError:
            await message.reply("🐺 Ой! В базе данных пока нет функции для усыновления. Скажи программисту, чтобы добавил!")
        return

    if t_low.startswith(("/ник ", "ник ")):
        new_nick = content.split(" ", 1)[1].strip()[:25]
        await db.set_user_field(user.id, chat_id, "nickname", new_nick)
        await message.reply(f"🐺 Отлично! Теперь в пещере тебя зовут <b>{new_nick}</b>!", parse_mode="HTML")
        return

    if t_low.startswith(("/награда", "наградить")):
        tid, tname, _ = await resolve_target(message, content)
        if tid:
            award_text = re.sub(r"^(/награда|наградить)\s*(@\w+)?\s*", "", content, flags=re.IGNORECASE).strip() or "Верный друг стаи"
            tdata = await db.get_user(tid, chat_id)
            if tdata:
                aw = json.loads(tdata.get("awards") or "[]")
                aw.append(award_text[:30])
                await db.set_user_field(tid, chat_id, "awards", json.dumps(aw, ensure_ascii=False))
                await message.reply(f"🏆 <b>{tname}</b> получает награду: <i>«{award_text[:30]}»</i>!", parse_mode="HTML")
        return

    if t_low.startswith(("/пара", "/брак")):
        is_marry = t_low.startswith("/брак")
        tid, tname, _ = await resolve_target(message, content)
        if not tid or tid == user.id:
            await message.reply("🐺 Укажи участника через @юзернейм или ответь на его сообщение!")
            return
        rtype = "marry" if is_marry else "pair"
        action_txt = "предлагает руку, сердце и брак" if is_marry else "предлагает стать парой"
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="💖 Да", callback_data=f"rel_{rtype}_yes_{user.id}_{tid}"),
            InlineKeyboardButton(text="💔 Нет", callback_data=f"rel_{rtype}_no_{user.id}_{tid}")
        ]])
        await message.reply(f"🐺 <b>{user.first_name}</b> {action_txt} участнику <b>{tname}</b>! Что ответишь?", reply_markup=kb, parse_mode="HTML")
        return

    if t_low.startswith("/варн"):
        member = await bot.get_chat_member(chat_id, user.id)
        if member.status not in ("administrator", "creator"):
            await message.reply("🐺 Выдавать и снимать варны могут только админы!")
            return
        tid, tname, _ = await resolve_target(message, content)
        if not tid:
            await message.reply("🐺 Укажи нарушителя (@юзернейм или реплай).")
            return
        if "снять" in t_low:
            await db.clear_warns(tid, chat_id)
            await message.reply(f"🐺 Все варны с участника <b>{tname}</b> сняты! Можешь гулять спокойно.", parse_mode="HTML")
            return
        dur = parse_duration(content)
        class DummyUser:
            id = tid
            first_name = tname
            username = ""
        await punish_user(message, "WARN", "нарушение правил пещеры", delete_msg=False, duration_sec=dur, target_user=DummyUser())
        return

    if t_low.startswith(("/flirt", f"/flirt@{bot_info.username.lower()}")):
        if message.chat.type != "private" and user.id != 1087968824:
            member = await bot.get_chat_member(chat_id, user.id)
            if member.status not in ("administrator", "creator"):
                await message.reply("🐺 Рык! Включать флирт-RP могут только администраторы чата!")
                return
        f_data = json.load(open("flirt_cfg.json")) if os.path.exists("flirt_cfg.json") else {}
        new_val = not f_data.get(str(chat_id), False)
        f_data[str(chat_id)] = new_val
        json.dump(f_data, open("flirt_cfg.json", "w"))
        status = "включены 💖" if new_val else "выключены 🔒"
        await message.reply(f"🐺 Флирт-RP команды в этом чате теперь <b>{status}</b>!", parse_mode="HTML")
        return

    if content.startswith("/"):
        cmd = t_low[1:].split()[0]
        f_on = json.load(open("flirt_cfg.json")).get(str(chat_id), False) if os.path.exists("flirt_cfg.json") else False
        available_rp = {**feat.RP_ACTIONS, **(feat.RP_FLIRT_ADMIN if f_on else {})}
        if cmd in available_rp:
            tid, tname, _ = await resolve_target(message, content)
            if tid:
                await message.reply(f"🐾 <b>{user.first_name}</b> {available_rp[cmd]} <b>{tname}</b>!", parse_mode="HTML")
            else:
                await message.reply(f"🐾 <b>{user.first_name}</b> {available_rp[cmd]} всех в пещере!", parse_mode="HTML")
            return

    is_reply_to_bot = message.reply_to_message and message.reply_to_message.from_user and message.reply_to_message.from_user.id == bot_info.id
    triggers = ["эклипс", "эклипс бот", "волчица", f"@{bot_info.username.lower()}"]
    is_called = is_reply_to_bot or any(tr in t_low for tr in triggers)

    if is_called:
        if any(bad in t_low for bad in LEWD_AND_BAD_WORDS):
            lewd_strikes[user.id] += 1
            if lewd_strikes[user.id] == 1:
                await message.reply("🐺 <i>*Грозно рычит и прижимает уши*</i> Я не буду повторять пошлости и гадости про алкоголь или сигареты! Ещё раз — получишь варн!", parse_mode="HTML")
            else:
                await punish_user(message, "WARN", "непристойные просьбы или 18+ темы")
            return
        if any(ins in t_low for ins in INSULT_WORDS):
            insult_strikes[user.id] += 1
            await db.track_user(user.id, chat_id, user.username, user.first_name, inc_msg=False, toxic_delta=10)
            if insult_strikes[user.id] <= 2:
                await message.reply("🐺 <i>*Грустно опускает ушки*</i> Эй, мне вообще-то неприятно слышать такое! Перестань обзываться, иначе я не стерплю...", parse_mode="HTML")
            else:
                insult_strikes[user.id] = 0
                await punish_user(message, "WARN", "оскорбления хранительницы пещеры")
            return
        await process_wolf_request(message, content, settings)

@dp.message(F.sticker)
async def handle_sticker(message: Message):
    s = message.sticker
    name = (s.set_name or "").lower()
    if any(safe in name for safe in SAFE_PACKS): return
    if any(bad in name for bad in ["porn", "sex", "18+", "слив"]):
        await punish_user(message, "BAN", "запрещенный стикерпак")
        return
    fid = s.thumbnail.file_id if (s.is_animated or s.is_video) and s.thumbnail else s.file_id
    if fid:
        v = await check_image_with_ai(fid)
        if v in ("BAN", "WARN"): await punish_user(message, v, "запрещенный контент на стикере")

@dp.message(F.photo)
async def handle_photo(message: Message):
    p = message.photo[-2] if len(message.photo) > 1 else message.photo[-1]
    v = await check_image_with_ai(p.file_id)
    if v in ("BAN", "WARN"): await punish_user(message, v, "запрещенное изображение")

@dp.message(F.voice)
async def handle_voice(message: Message):
    if not audio_text_ai or message.voice.duration > 45:
        return
    try:
        file = await bot.get_file(message.voice.file_id)
        buf = io.BytesIO()
        await bot.download_file(file.file_path, buf)
        buf.seek(0)
        buf.name = "voice.ogg"
        tr = await audio_text_ai.audio.transcriptions.create(file=buf, model="whisper-large-v3", language="ru")
        txt = tr.text or ""
        t_low = txt.lower()
        if any(w in t_low for w in INSTANT_BAN_WORDS):
            await punish_user(message, "BAN", "запрещенный контент (в голосовом)")
            return
        if any(w in t_low for w in WARN_WORDS):
            await punish_user(message, "WARN", "запрещенную рекламу (в голосовом)")
            return
        bot_info = await bot.get_me()
        is_reply_to_bot = message.reply_to_message and message.reply_to_message.from_user and message.reply_to_message.from_user.id == bot_info.id
        if is_reply_to_bot or any(tr_w in t_low for tr_w in ["эклипс", "эклипс бот", "волчица", f"@{bot_info.username.lower()}"]):
            settings = await db.get_chat_settings(message.chat.id)
            await process_wolf_request(message, txt, settings)
    except Exception:
        pass

async def handle_ping(request):
    return web.Response(text="Волчица Эклипс на страже пещеры!")

async def main():
    await db.init_db()
    await set_commands(bot)
    app = web.Application()
    app.router.add_get("/", handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", 8080)))
    await site.start()
    await dp.start_polling(bot, allowed_updates=["message", "callback_query", "chat_member"])

if __name__ == "__main__":
    asyncio.run(main())
