import io
import os
import re
import time
import json
import urllib.parse
import aiohttp
from PIL import Image, ImageDraw, ImageFont
from youtubesearchpython.__future__ import VideosSearch

FONT_PATH = "DejaVuSans.ttf"
FONT_URL = "https://github.com"

async def ensure_font():
    if not os.path.exists(FONT_PATH):
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(FONT_URL, timeout=15) as resp:
                    if resp.status == 200:
                        data = await resp.read()
                        with open(FONT_PATH, "wb") as f:
                            f.write(data)
        except Exception:
            pass

def get_font(size: int):
    if os.path.exists(FONT_PATH):
        return ImageFont.truetype(FONT_PATH, size)
    return ImageFont.load_default()

def calculate_kick_chance(user: dict, warns_count: int, max_warns: int) -> int:
    chance = user.get("toxicity", 0)
    if max_warns > 0:
        chance += int((warns_count / max_warns) * 55)
    else:
        chance += warns_count * 10
    if user.get("msg_week", 0) < 3:
        chance += 10
    return max(1, min(99, chance))
async def generate_profile_card(user: dict, partner_name: str, spouse_name: str, warns_count: int, max_warns: int) -> io.BytesIO:
    await ensure_font()
    img = Image.new("RGB", (820, 420), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    f_title = get_font(18)
    f_axis = get_font(13)
    draw.text((280, 18), "Статистика активности за 365 дней", fill=(90, 90, 90), font=f_title)
    msg_today = max(1, user.get("msg_day", 1))
    top_val = max(5, msg_today + 2)
    for i in range(6):
        y = 65 + i * 52
        draw.line([(50, y), (760, y)], fill=(235, 235, 235), width=1)
        val = int(top_val - (top_val / 5) * i)
        draw.text((772, y - 8), str(val), fill=(130, 130, 130), font=f_axis)
    bar_h = max(18, min(260, int((msg_today / top_val) * 260)))
    draw.rectangle([340, 325 - bar_h, 470, 325], fill=(124, 158, 69))
    draw.text((385, 336), time.strftime("%d.%m"), fill=(100, 100, 100), font=f_axis)
    draw.text((388, 353), time.strftime("%Y"), fill=(100, 100, 100), font=f_axis)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf

def parse_views(views_str: str) -> int:
    if not views_str:
        return 0
    digits = re.sub(r"\D", "", views_str)
    return int(digits) if digits else 0

def get_contextual_wish(query: str) -> str:
    q = query.lower()
    if any(w in q for w in ["рецепт", "блин", "еда", "готовить", "торт", "суп", "пирог", "салат", "вкусн", "ужин", "завтрак"]):
        return "Приятного аппетита! 🥞✨"
    if any(w in q for w in ["игр", "прохожден", "гайд", "roblox", "dandy", "денди", "майнкрафт"]):
        return "Удачной игры и побольше побед! 🎮🐾"
    if any(w in q for w in ["музык", "песн", "клип", "трек", "ремикс"]):
        return "Приятного прослушивания! 🎧🎶"
    if any(w in q for w in ["фильм", "сериал", "мульт", "трейлер", "обзор"]):
        return "Уютного просмотра! 🍿🐺"
    return "Вот самое популярное видео по твоему запросу, приятного просмотра! 🐺✨"

async def search_youtube_top(query: str) -> str:
    try:
        yt_host = "https://youtube.com"
        search_url = f"{yt_host}/results?search_query={urllib.parse.quote(query)}&sp=CAMSAhAB"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        async with aiohttp.ClientSession() as session:
            async with session.get(search_url, headers=headers, timeout=12) as resp:
                html = await resp.text()
        video_ids = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
        titles = re.findall(r'"title":\{"runs":\[\{"text":"([^"]+)"\}\]', html)
        if not video_ids:
            return "🐺 Прости, я обнюхала весь YouTube, но ничего подходящего не нашла!"
        vid = video_ids[0]
        title = titles[0] if titles else query
        wish = get_contextual_wish(query)
        video_link = f"{yt_host}/watch?v={vid}"
        return f"🐺 Нашла для тебя топ-видео: <b>{title}</b>\n🔗 {video_link}\n\n<i>{wish}</i>"
    except Exception:
        return "🐺 Упс, лапки запутались при поиске на YouTube. Попробуй чуть позже!"

async def get_weekly_weather(city: str) -> str:
    try:
        async with aiohttp.ClientSession() as session:
            geo_base = "https://open-meteo.com"
            geo_url = f"{geo_base}/v1/search?name={urllib.parse.quote(city)}&count=1&language=ru&format=json"
            async with session.get(geo_url, timeout=10) as r:
                geo = await r.json()
            if not geo.get("results"):
                return f"🐺 Не смогла найти город <b>{city}</b> на карте пещеры!"
            loc = geo["results"][0]
            lat, lon, name = loc["latitude"], loc["longitude"], loc["name"]

            w_base = "https://open-meteo.com"
            w_url = (
                f"{w_base}/v1/forecast?latitude={lat}&longitude={lon}"
                f"&hourly=temperature_2m,precipitation_probability&timezone=auto&forecast_days=7"
            )
            async with session.get(w_url, timeout=10) as r:
                w = await r.json()

            times = w["hourly"]["time"]
            temps = w["hourly"]["temperature_2m"]
            probs = w["hourly"]["precipitation_probability"]

            days = {}
            for t, temp, prob in zip(times, temps, probs):
                date_part, hour_part = t.split("T")
                if hour_part in ("09:00", "15:00", "21:00"):
                    days.setdefault(date_part, []).append(f"{hour_part}: {temp:+.0f}°C (осадки {prob}%)")

            lines = [f"🐺 <b>Прогноз погоды для г. {name} на неделю:</b>\n"]
            for d, entries in list(days.items())[:7]:
                d_fmt = ".".join(reversed(d.split("-")))
                lines.append(f"📅 <b>{d_fmt}</b>: " + " | ".join(entries))
            return "\n".join(lines)
    except Exception:
        return "🐺 Не удалось узнать погоду, ветер сдул мои записи!"

async def generate_ai_image(prompt: str) -> bytes | None:
    try:
        encoded = urllib.parse.quote(prompt)
        img_base = "https://pollinations.ai"
        url = f"{img_base}/prompt/{encoded}?width=768&height=768&nologo=true&safe=true"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=30) as resp:
                if resp.status == 200:
                    return await resp.read()
    except Exception:
        return None
    return None
    try:
        search = VideosSearch(query, limit=8)
        res = await search.next()
        videos = res.get("result", [])
        if not videos:
            return "🐺 Прости, я обнюхала весь YouTube, но ничего подходящего не нашла!"
        best = max(videos, key=lambda v: parse_views(v.get("viewCount", {}).get("text", "0")))
        title = best.get("title", "Видео")
        link = best.get("link", "")
        views = best.get("viewCount", {}).get("short", "")
        wish = get_contextual_wish(query)
        return f"🐺 Нашла для тебя топ-видео: <b>{title}</b> ({views})\n🔗 {link}\n\n<i>{wish}</i>"
    except Exception:
        return "🐺 Упс, лапки запутались при поиске на YouTube. Попробуй чуть позже!"

async def get_weekly_weather(city: str) -> str:
    try:
        async with aiohttp.ClientSession() as session:
            geo_url = f"https://open-meteo.com{urllib.parse.quote(city)}&count=1&language=ru&format=json"
            async with session.get(geo_url, timeout=10) as r:
                geo = await r.json()
            if not geo.get("results"):
                return f"🐺 Не смогла найти город <b>{city}</b> на карте пещеры!"
            loc = geo["results"][0]
            lat, lon, name = loc["latitude"], loc["longitude"], loc["name"]

            w_url = (
                f"https://open-meteo.com{lat}&longitude={lon}"
                f"&hourly=temperature_2m,precipitation_probability&timezone=auto&forecast_days=7"
            )
            async with session.get(w_url, timeout=10) as r:
                w = await r.json()

            times = w["hourly"]["time"]
            temps = w["hourly"]["temperature_2m"]
            probs = w["hourly"]["precipitation_probability"]

            days = {}
            for t, temp, prob in zip(times, temps, probs):
                date_part, hour_part = t.split("T")
                if hour_part in ("09:00", "15:00", "21:00"):
                    days.setdefault(date_part, []).append(f"{hour_part}: {temp:+.0f}°C (осадки {prob}%)")

            lines = [f"🐺 <b>Прогноз погоды для г. {name} на неделю:</b>\n"]
            for d, entries in list(days.items())[:7]:
                d_fmt = ".".join(reversed(d.split("-")))
                lines.append(f"📅 <b>{d_fmt}</b>: " + " | ".join(entries))
            return "\n".join(lines)
    except Exception:
        return "🐺 Не удалось узнать погоду, ветер сдул мои записи!"

async def generate_ai_image(prompt: str) -> bytes | None:
    try:
        encoded = urllib.parse.quote(prompt)
        url = f"https://pollinations.ai{encoded}?width=768&height=768&nologo=true&safe=true"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=30) as resp:
                if resp.status == 200:
                    return await resp.read()
    except Exception:
        return None
    return None

RP_ACTIONS = {
    "поцеловать": "нежно поцеловал(а)", "обнять": "крепко обнял(а)", "погладить": "ласково погладил(а) по голове",
    "укусить": "игриво укусил(а) за бочок", "лизнуть": "дружелюбно лизнул(а) в щёчку", "покормить": "вкусно покормил(а)",
    "ударить": "легонько стукнул(а)", "шлёпнуть": "шутливо шлёпнул(а)", "пожатьруку": "крепко пожал(а) руку",
    "датьпять": "дал(а) пять", "похвалить": "искренне похвалил(а)", "утешить": "тепло утешил(а)",
    "пощекотать": "весело пощекотал(а)", "подмигнуть": "заговорщически подмигнул(а)", "улыбнуться": "тепло улыбнулся(ась)",
    "помахать": "приветливо помахал(а)", "поклониться": "уважительно поклонился(ась)", "прижать": "нежно прижал(а) к себе",
    "понюхать": "любопытно понюхал(а)", "почесать": "почесал(а) за ушком", "напугать": "внезапно выпрыгнул(а) и напугал(а)",
    "подаритьцветы": "подарил(а) букет цветов", "подаритьконфету": "угостил(а) сладкой конфетой", "подаритьторт": "подарил(а) огромный торт",
    "угоститьчаем": "налил(а) горячего чая", "угоститькофе": "сварил(а) ароматный кофе", "угоститьблинами": "угостил(а) горячими блинчиками",
    "позватьгулять": "позвал(а) гулять по пещере", "потанцевать": "закружил(а) в весёлом танце", "попеть": "спел(а) песенку для",
    "похлопать": "громко поаплодировал(а)", "поддержать": "морально поддержал(а)", "защитить": "грудью защитил(а)",
    "спрятать": "надёжно спрятал(а)", "найти": "успешно отыскал(а)", "разбудить": "аккуратно разбудил(а)",
    "уложитьспать": "укрыл(а) пледом и уложил(а) спать", "пожелатьснов": "пожелал(а) сладких снов", "посмотреть": "пристально посмотрел(а) на",
    "обидеться": "надул(а) щёки и обиделся(ась) на", "простить": "великодушно простил(а)", "помириться": "помирился(ась) с",
    "поспорить": "затеял(а) жаркий спор с", "согласиться": "полностью согласился(ась) с", "поздравить": "радостно поздравил(а)",
    "поблагодарить": "от души поблагодарил(а)", "извиниться": "искренне извинился(ась) перед", "пошутить": "удачно пошутил(а) над",
    "рассмешить": "до слёз рассмешил(а)", "удивить": "приятно удивил(а)", "вдохновить": "вдохновил(а) на подвиги",
    "покружить": "весело покружил(а) на руках", "подбросить": "подбросил(а) вверх и поймал(а)", "поймать": "ловко поймал(а)",
    "толкнуть": "слегка толкнул(а) плечом", "подставитьплечо": "подставил(а) верное плечо", "вытеретьслёзы": "бережно вытер(ла) слёзы",
    "погреть": "согрел(а) в холодный вечер", "остудить": "освежил(а) прохладной водой", "накормитьпеченьем": "поделился(ась) печенькой с",
    "поделиться": "поделился(ась) последним кусочком с", "забрать": "забрал(а) к себе в логово", "пригласить": "пригласил(а) в гости",
    "проводить": "проводил(а) до дома", "встретить": "радостно встретил(а)", "помассировать": "сделал(а) расслабляющий массаж",
    "поправитьволосы": "аккуратно поправил(а) причёску", "надетькорону": "торжественно надел(а) корону на", "поклоняться": "восхищённо преклонился(ась) перед",
    "вызватьнадуэль": "вызвал(а) на честную дуэль", "победить": "одержал(а) верх над", "сдаться": "поднял(а) лапки и сдался(ась)",
    "спасти": "героически спас(ла)", "исцелить": "залечил(а) все ранки", "благословить": "благословил(а) на удачу",
    "заколдовать": "наложил(а) добрые чары на", "расколдовать": "снял(а) все чары с", "превратить": "превратил(а) в пушистого волчонка",
    "поиграть": "весело поиграл(а) с", "побегать": "устроил(а) забег наперегонки с", "попрыгать": "попрыгал(а) от радости рядом с",
    "помурчать": "уютно помурчал(а) для", "порычать": "игриво порычал(а) на", "повилятьхвостом": "радостно повилял(а) хвостом",
    "почесатьспинку": "почесал(а) спинку", "подаритьзвезду": "достал(а) с неба звезду для", "подаритьлуну": "подарил(а) кусочек луны",
    "подаритьсердце": "отдал(а) своё сердечко", "признаться": "смущённо признался(ась) в симпатии", "сделатькомплимент": "сделал(а) чудесный комплимент",
    "похвалитьнаряд": "оценил(а) стильный образ", "сфотографировать": "сделал(а) классное фото с", "нарисовать": "нарисовал(а) портрет",
    "написатьстих": "сочинил(а) стихотворение для", "сыгратьнагитаре": "сыграл(а) мелодию для", "укрыть": "заботливо укрыл(а) одеялом",
    "подуть": "подул(а) на ушибленное место", "пожалеть": "искренне пожалел(а)", "поболеть": "громко поболел(а) за",
    "наградить": "вручил(а) медаль за отвагу", "посвятитьврыцари": "посвятил(а) в рыцари пещеры", "пожатьлапу": "дружески пожал(а) лапу",
    "потеретьсяносом": "ласково потёрся(ась) носиком о", "облизнутьнос": "чмокнул(а) в носик", "подаритьулыбку": "подарил(а) самую яркую улыбку"
    "уложитьспать": "укрыл(а) пледом и уложил(а) спать", "пожелатьснов": "пожелал(а) сладких снов", "посмотреть": "пристально посмотрел(а) на",
    "обидеться": "надул(а) щёки и обиделся(ась) на", "простить": "великодушно простил(а)", "помириться": "помирился(ась) с",
    "поспорить": "затеял(а) жаркий спор с", "согласиться": "полностью согласился(ась) с", "поздравить": "радостно поздравил(а)",
    "поблагодарить": "от души поблагодарил(а)", "извиниться": "искренне извинился(ась) перед", "пошутить": "удачно пошутил(а) над",
    "рассмешить": "до слёз рассмешил(а)", "удивить": "приятно удивил(а)", "вдохновить": "вдохновил(а) на подвиги",
    "покружить": "весело покружил(а) на руках", "подбросить": "подбросил(а) вверх и поймал(а)", "поймать": "ловко поймал(а)",
    "толкнуть": "слегка толкнул(а) плечом", "подставитьплечо": "подставил(а) верное плечо", "вытеретьслёзы": "бережно вытер(ла) слёзы",
    "погреть": "согрел(а) в холодный вечер", "остудить": "освежил(а) прохладной водой", "накормитьпеченьем": "поделился(ась) печенькой с",
    "поделиться": "поделился(ась) последним кусочком с", "забрать": "забрал(а) к себе в логово", "пригласить": "пригласил(а) в гости",
    "проводить": "проводил(а) до дома", "встретить": "радостно встретил(а)", "помассировать": "сделал(а) расслабляющий массаж",
    "поправитьволосы": "аккуратно поправил(а) причёску", "надетькорону": "торжественно надел(а) корону на", "поклоняться": "восхищённо преклонился(ась) перед",
    "вызватьнадуэль": "вызвал(а) на честную дуэль", "победить": "одержал(а) верх над", "сдаться": "поднял(а) лапки и сдался(ась)",
    "спасти": "героически спас(ла)", "исцелить": "залечил(а) все ранки", "благословить": "благословил(а) на удачу",
    "заколдовать": "наложил(а) добрые чары на", "расколдовать": "снял(а) все чары с", "превратить": "превратил(а) в пушистого волчонка",
    "поиграть": "весело поиграл(а) с", "побегать": "устроил(а) забег наперегонки с", "попрыгать": "попрыгал(а) от радости рядом с",
    "помурчать": "уютно помурчал(а) для", "порычать": "игриво порычал(а) на", "повилятьхвостом": "радостно повилял(а) хвостом",
    "почесатьспинку": "почесал(а) спинку", "подаритьзвезду": "достал(а) с неба звезду для", "подаритьлуну": "подарил(а) кусочек луны",
    "подаритьсердце": "отдал(а) своё сердечко", "признаться": "смущённо признался(ась) в симпатии", "сделатькомплимент": "сделал(а) чудесный комплимент",
    "похвалитьнаряд": "оценил(а) стильный образ", "сфотографировать": "сделал(а) классное фото с", "нарисовать": "нарисовал(а) портрет",
    "написатьстих": "сочинил(а) стихотворение для", "сыгратьнагитаре": "сыграл(а) мелодию для", "укрыть": "заботливо укрыл(а) одеялом",
    "подуть": "подул(а) на ушибленное место", "пожалеть": "искренне пожалел(а)", "поболеть": "громко поболел(а) за",
    "наградить": "вручил(а) медаль за отвагу", "посвятитьврыцари": "посвятил(а) в рыцари пещеры", "пожатьлапу": "дружески пожал(а) лапу",
    "потеретьсяносом": "ласково потёрся(ась) носиком о", "облизнутьнос": "чмокнул(а) в носик", "подаритьулыбку": "подарил(а) самую яркую улыбку"
}
