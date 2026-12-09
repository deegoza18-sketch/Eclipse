    if t_low in ("кто я", "кто я?", "/me", "профиль"):
        u_data = await db.get_user(user.id, chat_id)
        p_data = await db.get_user(u_data["partner_id"], chat_id) if u_data["partner_id"] else None
        s_data = await db.get_user(u_data["spouse_id"], chat_id) if u_data["spouse_id"] else None
        w_cnt = await db.get_active_warns_count(user.id, chat_id)
        card = await feat.generate_profile_card(u_data, p_data["first_name"] if p_data else None, s_data["first_name"] if s_data else None, w_cnt, settings["max_warns"])
        await message.reply_photo(BufferedInputFile(card.read(), filename="profile.png"))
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

    if content.startswith("/"):
        cmd = t_low[1:].split()[0]
        if cmd in feat.RP_ACTIONS:
            tid, tname, _ = await resolve_target(message, content)
            if tid:
                await message.reply(f"🐾 <b>{user.first_name}</b> {feat.RP_ACTIONS[cmd]} <b>{tname}</b>!", parse_mode="HTML")
            else:
                await message.reply(f"🐾 <b>{user.first_name}</b> {feat.RP_ACTIONS[cmd]} всех в пещере!", parse_mode="HTML")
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
        if is_reply_to_bot or any(tr_w in t_low for tr_w in ["эклипс", "эклипс бот", "волчица"]):
            settings = await db.get_chat_settings(message.chat.id)
            await process_wolf_request(message, txt, settings)
    except Exception:
        pass

async def handle_ping(request):
    return web.Response(text="Волчица Эклипс на страже пещеры!")

async def main():
    await db.init_db()
    app = web.Application()
    app.router.add_get("/", handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", 8080)))
    await site.start()
    await dp.start_polling(bot, allowed_updates=["message", "callback_query", "chat_member"])

if __name__ == "__main__":
    asyncio.run(main())
