import io
import os
import re
import time
import urllib.parse
import aiohttp
from PIL import Image, ImageDraw, ImageFont
from openai import AsyncOpenAI

OPENROUTER_API_KEY = "ТВОЙ_КЛЮЧ_OPENROUTER"

ai_client = AsyncOpenAI(
    base_url="https://openrouter.ai",
    api_key=OPENROUTER_API_KEY,
)

BAD_WORDS = [
    "хуй", "пизд", "бля", "еба", "ёба", "сук", "мудак", "гандон", "шлюх", "пидор",
    "порно", "секс", "эротик", "nsfw", "18+", "голая", "голый", "хентай",
    "суицид", "убийств", "наркот", "террор", "наци", "свастик"
]

SYSTEM_PROMPT = (
    "Ты — дружелюбная бот-волчица Эклипс, хранительница чата-пещеры. Отвечай участникам от женского лица. "
    "Правила: отвечай очень коротко (строго 1–2 предложения), без воды, мило и в характере волчицы. "
    "Категорически запрещено использовать мат, грубости, темы 18+, жестокость и политику."
)

def has_bad_words(text: str) -> bool:
    text_lower = text.lower()
    return any(word in text_lower for word in BAD_WORDS)

async def ask_ai_reply(user_text: str) -> str:
    try:
        response = await ai_client.chat.completions.create(
            model="google/gemini-2.0-flash-001",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_text}
            ],
            max_tokens=150,
            temperature=0.7
        )
        reply = response.choices[0].message.content.strip()
        if has_bad_words(reply):
            return "🐺 Фыр! Я не буду говорить на такие темы. Давай лучше о чём-нибудь хорошем!"
        return reply
    except Exception:
        return "🐺 Упс, у меня лапки запутались, не могу сейчас ответить..."

async def generate_ai_image(prompt: str) -> bytes | None:
    try:
        encoded = urllib.parse.quote(prompt)
        url = f"https://pollinations.ai{encoded}?width=768&height=768&nologo=true&safe=true"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=35) as resp:
                if resp.status == 200:
                    return await resp.read()
    except Exception:
        return None
    return None

FONT_PATH = "DejaVuSans.ttf"
FONT_URL = "https://github.com"

async def ensure_font():
    if not os.path.exists(FONT_PATH):
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(FONT_URL, timeout=15) as resp:
                    if resp.status == 200:
                        with open(FONT_PATH, "wb") as f:
                            f.write(await resp.read())
        except Exception:
            pass

def get_font(size: int):
    return ImageFont.truetype(FONT_PATH, size) if os.path.exists(FONT_PATH) else ImageFont.load_default()

def calculate_kick_chance(user: dict, warns_count: int, max_warns: int) -> int:
    chance = user.get("toxicity", 0) + (int((warns_count / max_warns) * 55) if max_warns > 0 else warns_count * 10)
    if user.get("msg_week", 0) < 3:
        chance += 10
    return max(1, min(99, chance))

async def generate_profile_card(user: dict, partner_name: str, spouse_name: str, warns_count: int, max_warns: int) -> io.BytesIO:
    await ensure_font()
    img = Image.new("RGB", (820, 420), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    f_title, f_axis = get_font(18), get_font(13)
    draw.text((280, 18), "Статистика активности за 365 дней", fill=(90, 90, 90), font=f_title)
    msg_today = max(1, user.get("msg_day", 1))
    top_val = max(5, msg_today + 2)
    for i in range(6):
        y = 65 + i * 52
        draw.line([(50, y), (760, y)], fill=(235, 235, 235), width=1)
        draw.text((772, y - 8), str(int(top_val - (top_val / 5) * i)), fill=(130, 130, 130), font=f_axis)
    bar_h = max(18, min(260, int((msg_today / top_val) * 260)))
    draw.rectangle([340, 325 - bar_h, 470, 325], fill=(124, 158, 69))
    draw.text((385, 336), time.strftime("%d.%m"), fill=(100, 100, 100), font=f_axis)
    draw.text((388, 353), time.strftime("%Y"), fill=(100, 100, 100), font=f_axis)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf

async def search_youtube_top(query: str) -> str:
    try:
        search_url = f"https://youtube.com{urllib.parse.quote(query)}&sp=CAMSAhAB"
        headers = {"User-Agent": "Mozilla/5.0"}
        async with aiohttp.ClientSession() as session:
            async with session.get(search_url, headers=headers, timeout=12) as resp:
                html = await resp.text()
        video_ids = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
        titles = re.findall(r'"title":\{"runs":\[\{"text":"([^"]+)"\}\]', html)
        if not video_ids:
            return "🐺 Прости, я обнюхала весь YouTube, но ничего подходящего не нашла!"
        return f"🐺 Нашла для тебя топ-видео: <b>{titles[0] if titles else query}</b>\n🔗 https://youtube.com{video_ids[0]}"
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
            w_url = f"https://open-meteo.com{loc['latitude']}&longitude={loc['longitude']}&hourly=temperature_2m,precipitation_probability&timezone=auto&forecast_days=7"
            async with session.get(w_url, timeout=10) as r:
                w = await r.json()
            days = {}
            for t, temp, prob in zip(w["hourly"]["time"], w["hourly"]["temperature_2m"], w["hourly"]["precipitation_probability"]):
                d, h = t.split("T")
                if h in ("09:00", "15:00", "21:00"):
                    days.setdefault(d, []).append(f"{h}: {temp:+.0f}°C ({prob}%)")
            lines = [f"🐺 <b>Прогноз погоды для г. {loc['name']} на неделю:</b>\n"]
            for d, entries in list(days.items())[:7]:
                lines.append(f"📅 <b>{'.'.join(reversed(d.split('-')))}</b>: " + " | ".join(entries))
            return "\n".join(lines)
    except Exception:
        return "🐺 Не удалось узнать погоду, ветер сдул мои записи!"

RP_LOVE = {
    "поцеловать": "нежно поцеловал(а)", "обнять": "крепко обнял(а)", "погладить": "ласково погладил(а) по голове",
    "лизнуть": "дружелюбно лизнул(а) в щёчку", "прижать": "нежно прижал(а) к себе", "помурчать": "уютно помурчал(а) для",
    "потеретьсяносом": "ласково потёрся(ась) носиком о", "облизнутьнос": "чмокнул(а) в носик", "подаритьцветы": "подарил(а) букет цветов",
    "подаритьсердце": "отдал(а) своё сердечко", "признаться": "смущённо признался(ась) в симпатии", "улыбнуться": "тепло улыбнулся(ась)",
    "почесать": "почесал(а) за ушком", "укрыть": "заботливо укрыл(а) одеялом", "погреть": "согрел(а) в холодный вечер"
}

RP_NEGATIVE = {
    "ударить": "легонько стукнул(а)", "убить": "шутливо «убил(а)» тапком", "укусить": "игриво укусил(а) за бочок",
    "шлёпнуть": "шутливо шлёпнул(а)", "толкнуть": "слегка толкнул(а) плечом", "обидеться": "надул(а) щёки и обиделся(ась) на",
    "порычать": "грозно порычал(а) на", "напугать": "внезапно выпрыгнул(а) и напугал(а)", "поспорить": "затеял(а) жаркий спор с",
    "вызватьнадуэль": "вызвал(а) на честную дуэль", "победить": "одержал(а) верх над", "забрать": "утащил(а) к себе в логово",
    "пощекотать": "безжалостно защекотал(а)", "остудить": "облил(а) холодной водой", "спрятать": "надёжно спрятал(а)"
}

RP_FLIRT_ADMIN = {
    "соблазнить": "игриво соблазнил(а)", "зацеловать": "страстно зацеловал(а)", "прижатькстене": "прижал(а) к стенке пещеры",
    "поцеловатьвшею": "нежно поцеловал(а) в шею", "укуситьзаушко": "игриво прикусил(а) за ушко", "пофлиртовать": "открыто пофлиртовал(а) с"
}

RP_ACTIONS = {**RP_LOVE, **RP_NEGATIVE}
