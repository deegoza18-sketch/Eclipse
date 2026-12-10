import json
import aiosqlite
import time
import random

DB_PATH = "eclipse_bot.db"

EMOJI_POOL = [
    # Эмоции и лица
    "😀", "😃", "😄", "😁", "😆", "😅", "🤣", "😂", "🙂", "🙃", "😉", "😊", "😇", "🥰", "😍", "🤩", "😘", "😗", "😚", "😙",
    "🥲", "😋", "😛", "😜", "🤪", "😝", "🤑", "🤗", "🤭", "🤫", "🤔", "🤐", "🤨", "😐", "😑", "😶", "😏", "😒", "🙄", "😬",
    "🤥", "😌", "😔", "😪", "🤤", "😴", "😷", "🤒", "🤕", "🤢", "🤮", "🤧", "🥵", "🥶", "🥴", "😵", "🤯", "🤠", "🥳", "🥸",
    "😎", "🤓", "🧐", "😕", "😟", "🙁", "😮", "😯", "😲", "😳", "🥺", "😦", "😧", "😨", "😰", "😥", "😢", "😭", "😱", "😖",
    "😣", "😞", "😓", "😩", "😫", "🥱", "😤", "😡", "😠", "🤬", "😈", "👿", "💀", "💩", "🤡", "👹", "👺", "👻", "👽", "👾", "🤖",
    # Животные и природа
    "🐵", "🐒", "🦍", "🦧", "🐶", "🐕", "🦮", "🐩", "🐺", "🦊", "🦝", "🐱", "🐈", "🦁", "🐯", "🐅", "🐆", "🐴", "🐎", "🦄",
    "🦓", "🦌", "🦬", "🐮", "🐂", "🐃", "🐄", "🐷", "🐖", "🐗", "🐽", "🐏", "🐑", "🐐", "🐪", "🐫", "🦙", "🦒", "🐘", "🦣",
    "🦏", "🦛", "🐭", "🐁", "🐀", "🐹", "🐰", "🐇", "🐿", "🦫", "🦔", "🦇", "🐻", "🐨", "🐼", "🦥", "🦦", "🦨", "🦘", "🦡",
    "🐾", "🦃", "🐔", "🐓", "🐣", "🐤", "🐥", "🐦", "🐧", "🕊", "🦅", "🦆", "🦢", "🦉", "🦤", "🪶", "🦩", "🦚", "🦜", "🐸",
    "🐊", "🐢", "🦎", "🐍", "🐲", "🐉", "🦕", "🦖", "🐳", "🐋", "🐬", "🦭", "🐟", "🐠", "🐡", "🦈", "🐙", "🐚", "🐌", "🦋",
    "🐛", "🐜", "🐝", "🪲", "🐞", "🦗", "🪳", "🕷", "🕸", "🦂", "🦟", "🪰", "🪱", "🦠", "💐", "🌸", "💮", "🏵", "🌹", "🥀",
    "🌺", "🌻", "🌼", "🌷", "🌱", "🪴", "🌲", "🌳", "🌴", "🌵", "🌾", "🌿", "☘", "🍀", "🍁", "🍂", "🍃", "🍄", "🌰",
    # Еда и напитки
    "🍇", "🍈", "🍉", "🍊", "🍋", "🍌", "🍍", "🥭", "🍎", "🍏", "🍐", "🍑", "🍒", "🍓", "🫐", "🥝", "🍅", "🫒", "🥥", "🥑",
    "🍆", "🥔", "🥕", "🌽", "🌶", "🫑", "🥒", "🥬", "🥦", "🧄", "🧅", "🥜", "🫘", "🍞", "🥐", "🥖", "🫓", "🥨", "🥯", "🥞",
    "🧇", "🧀", "🍖", "🍗", "🥩", "🥓", "🍔", "🍟", "🍕", "🌭", "🥪", "🌮", "🌯", "🫔", "🥙", "🧆", "🥚", "🍳", "🥘", "🍲",
    "🫕", "🥣", "🥗", "🍿", "🧈", "🧂", "🥫", "🍱", "🍘", "🍙", "🍚", "🍛", "🍜", "🍝", "🍠", "🍢", "🍣", "🍤", "🍥", "🥮",
    "🍡", "🥟", "🥠", "🥡", "🦀", "🦞", "🦐", "🦑", "🦪", "🍦", "🍧", "🍨", "🍩", "🍪", "🎂", "🍰", "🧁", "🥧", "🍫", "🍬",
    "🍭", "🍮", "🍯", "🍼", "🥛", "☕", "🫖", "🍵", "🍶", "🍾", "🍷", "🍸", "🍹", "🍺", "🍻", "🥂", "🥃", "🫗", "🥤", "🧋",
    "🧃", "🧉", "🧊",
    # Космос, погода и места
    "🌍", "🌎", "🌏", "🌐", "🗺", "🧭", "🏔", "⛰", "🌋", "🗻", "🏕", "🏖", "🏜", "🏝", "🏞", "🏟", "🏛", "🏗", "🧱", "🪨",
    "🪵", "🛖", "🏘", "🏚", "🏠", "🏡", "🏢", "🏣", "🏤", "🏥", "🏦", "🏨", "🏩", "🏪", "🏫", "🏬", "🏭", "🏯", "🏰", "💒",
    "🗼", "🗽", "⛪", "🕌", "🛕", "🕍", "⛩", "🕋", "⛲", "⛺", "🌁", "🌃", "🏙", "🌄", "🌅", "🌆", "🌇", "🌉", "♨", "🎠",
    "🎡", "🎢", "💈", "🎪", "🚂", "🚃", "🚄", "🚅", "🚆", "🚇", "🚈", "🚉", "🚊", "🚝", "🚞", "🚋", "🚌", "🚍", "🚎", "🚐",
    "🚑", "🚒", "🚓", "🚔", "🚕", "🚖", "🚗", "🚘", "🚙", "🛻", "🚚", "🚛", "🚜", "🏎", "🏍", "🛵", "🦽", "🦼", "🛺", "🚲",
    "🛴", "🛹", "🛼", "🚏", "🛣", "🛤", "🛢", "⛽", "🚨", "🚥", "🚦", "🛑", "🚧", "⚓", "⛵", "🛶", "🚤", "🛳", "⛴", "🛥",
    "🚢", "✈", "🛩", "🛫", "🛬", "🪂", "💺", "🚁", "🚟", "🚠", "🚡", "🛰", "🚀", "🛸", "🛎", "🧳", "⌛", "⏳", "⌚", "⏰",
    "⏱", "⏲", "🕰", "🕛", "🕧", "🕐", "🕜", "🕑", "🕝", "🕒", "🕞", "🕓", "🕟", "🕔", "🕠", "🕕", "🕡", "🕖", "🕢", "🕗",
    "🕣", "🕘", "🕤", "🕙", "🕥", "🕚", "🕦", "🌑", "🌒", "🌓", "🌔", "🌕", "🌖", "🌗", "🌘", "🌙", "🌚", "🌛", "🌜", "🌡",
    "☀", "🌝", "🌞", "🪐", "⭐", "🌟", "🌠", "🌌", "☁", "⛅", "⛈", "🌤", "🌥", "🌦", "🌧", "🌨", "🌩", "🌪", "🌫", "🌬",
    "🌀", "🌈", "🌂", "☂", "☔", "⛱", "⚡", "❄", "☃", "⛄", "☄", "🔥", "💧", "🌊",
    # Праздники, спорт, музыка и предметы
    "🎃", "🎄", "🎆", "🎇", "🧨", "✨", "🎈", "🎉", "🎊", "🎋", "🎍", "🎎", "🎏", "🎐", "🎑", "🧧", "🎀", "🎁", "🎗", "🎟",
    "🎫", "🎖", "🏆", "🏅", "🥇", "🥈", "🥉", "⚽", "⚾", "🥎", "🏀", "🏐", "🏈", "🏉", "🎾", "🥏", "🎳", "🏏", "🏑", "🏒",
    "🥍", "🏓", "🏸", "🥊", "🥋", "🥅", "⛳", "⛸", "🎣", "🤿", "🎽", "🎿", "🛷", "🥌", "🎯", "🪀", "🪁", "🎱", "🔮", "🪄",
    "🧿", "🎮", "🕹", "🎰", "🎲", "🧩", "🧸", "🪅", "🪩", "🪆", "♠", "♥", "♦", "♣", "♟", "🃏", "🀄", "🎴", "🎭", "🖼",
    "🎨", "🧵", "🪡", "🧶", "🪢", "👓", "🕶", "🥽", "🥼", "🦺", "👔", "👕", "👖", "🧣", "🧤", "🧥", "🧦", "👗", "👘", "🥻",
    "🩱", "🩲", "🩳", "👙", "👚", "👛", "👜", "👝", "🛍", "🎒", "🩴", "👞", "👟", "🥾", "🥿", "👠", "👡", "🩰", "👢", "👑",
    "👒", "🎩", "🎓", "🧢", "🪖", "⛑", "📿", "💄", "💍", "💎", "🔇", "🔈", "🔉", "🔊", "📢", "📣", "📯", "🔔", "🔕", "🎼",
    "🎵", "🎶", "🎙", "🎚", "🎛", "🎤", "🎧", "📻", "🎷", "🪗", "🎸", "🎹", "🎺", "🎻", "🪕", "🥁", "🪘", "📱", "📲", "☎",
    "📞", "📟", "📠", "🔋", "🔌", "💻", "🖥", "🖨", "⌨", "🖱", "🖲", "💽", "💾", "💿", "📀", "🧮", "🎥", "🎞", "📽", "🎬",
    "📺", "📷", "📸", "📹", "📼", "🔍", "🔎", "🕯", "💡", "🔦", "🏮", "🪔", "📔", "📕", "📖", "📗", "📘", "📙", "📚", "📓",
    "📒", "📃", "📜", "📄", "📰", "🗞", "📑", "🔖", "🏷", "💰", "🪙", "💴", "💵", "💶", "💷", "💸", "💳", "🧾", "💹", "✉",
    "📧", "📨", "📩", "📤", "📥", "📦", "📫", "📪", "📬", "📭", "📮", "🗳", "✏", "✒", "🖋", "🖊", "🖌", "🖍", "📝", "💼",
    "📁", "📂", "🗂", "📅", "📆", "🗒", "🗓", "📇", "📈", "📉", "📊", "📋", "📌", "📍", "📎", "🖇", "📏", "📐", "✂", "🗃",
    "🗄", "🗑", "🔒", "🔓", "🔏", "🔐", "🔑", "🗝", "🔨", "🪓", "⛏", "⚒", "🛠", "🗡", "⚔", "🔫", "🪃", "🏹", "🛡", "🪚",
    "🔧", "🪛", "🔩", "⚙", "🗜", "⚖", "🦯", "🔗", "⛓", "🪝", "🧰", "🧲", "🪜", "⚗", "🧪", "🧫", "🧬", "🔬", "🔭", "📡",
    "💉", "🩸", "💊", "🩹", "🩺", "🚪", "🛗", "🪞", "🪟", "🛏", "🛋", "🪑", "🚽", "🪠", "🚿", "🛁", "🪤", "🪒", "🧴", "🧷",
    "🧹", "🧺", "🧻", "🪣", "🧼", "🫧", "🪥", "🧽", "🧯", "🛒",
    # Сердца и символы
    "❤", "🧡", "💛", "💚", "💙", "💜", "🤎", "🖤", "🤍", "💔", "❣", "💕", "💞", "💓", "💗", "💖", "💘", "💝", "💟", "☮",
    "✝", "☪", "🕉", "☸", "✡", "🔯", "🕎", "☯", "☦", "🛐", "⛎", "♈", "♉", "♊", "♋", "♌", "♍", "♎", "♏", "♐", "♑", "♒",
    "♓", "🆔", "⚛", "🉑", "☢", "☣", "📴", "📳", "🈶", "🈚", "🈸", "🈺", "🈷", "✴", "🆚", "💮", "🉐", "㊙", "㊗", "🈴",
    "🈵", "🈹", "🈲", "🅰", "🅱", "🆎", "🆑", "🅾", "🆘", "❌", "⭕", "🛑", "⛔", "📛", "🚫", "💯", "💢", "♨", "🚷", "🚯",
    "🚳", "🚱", "🔞", "📵", "🚭", "❗", "❕", "❓", "❔", "‼", "⁉", "🔅", "🔆", "〽", "⚠", "🚸", "🔱", "⚜", "🔰", "♻",
    "✅", "🈯", "💹", "❇", "✳", "❎", "🌐", "💠", "Ⓜ", "🌀", "💤", "🏧", "🚾", "♿", "🅿", "🈳", "🈂", "🛂", "🛃", "🛄",
    "🛅", "🚹", "🚺", "🚼", "🚻", "🚮", "🎦", "📶", "🈁", "🔣", "ℹ", "🔤", "🔡", "🔠", "🆖", "🆗", "🆙", "🆒", "🆕", "🆓",
    "0️⃣", "1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟", "🔢", "#️⃣", "*️⃣", "⏏", "▶", "⏸", "⏯", "⏹", "⏺",
    "⏭", "⏮", "⏩", "⏪", "⏫", "⏬", "◀", "🔼", "🔽", "➡", "⬅", "⬆", "⬇", "↗", "↘", "↙", "↖", "↕", "↔", "↪", "↩", "⤴",
    "⤵", "🔀", "🔁", "🔂", "🔄", "🔃", "🎵", "🎶", "➕", "➖", "➗", "✖", "♾", "💲", "💱", "™", "©", "®", "〰", "➰", "➿",
    "🔚", "🔙", "🔛", "🔝", "🔜", "✔", "☑", "🔘", "🔴", "🟠", "🟡", "🟢", "🔵", "🟣", "⚫", "⚪", "🟤", "🔺", "🔻", "🔸",
    "🔹", "🔶", "🔷", "🔳", "🔲", "▪", "▫", "◾", "◽", "◼", "◻", "🟥", "🟧", "🟨", "🟩", "🟦", "🟪", "⬛", "⬜", "🟫",
    "🔈", "🔇", "🔉", "🔊", "🔔", "🔕", "📣", "📢", "👁", "🗨", "💬", "💭", "🗯", "♠", "♣", "♥", "♦", "🃏", "🎴", "🀄",
    "🕐", "🕑", "🕒", "🕓", "🕔", "🕕", "🕖", "🕗", "🕘", "🕙", "🕚", "🕛"
]

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER,
                chat_id INTEGER,
                username TEXT,
                first_name TEXT,
                nickname TEXT,
                emoji TEXT DEFAULT '',
                in_call INTEGER DEFAULT 1,
                join_date INTEGER,
                msg_day INTEGER DEFAULT 0,
                msg_week INTEGER DEFAULT 0,
                msg_month INTEGER DEFAULT 0,
                msg_year INTEGER DEFAULT 0,
                last_day TEXT,
                last_week TEXT,
                last_month TEXT,
                last_year TEXT,
                partner_id INTEGER DEFAULT 0,
                spouse_id INTEGER DEFAULT 0,
                divorces INTEGER DEFAULT 0,
                children TEXT DEFAULT '[]',
                awards TEXT DEFAULT '[]',
                toxicity INTEGER DEFAULT 0,
                PRIMARY KEY (user_id, chat_id)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS warns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                chat_id INTEGER,
                reason TEXT,
                expires_at INTEGER
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS chat_settings (
                chat_id INTEGER PRIMARY KEY,
                lang TEXT DEFAULT 'ru',
                max_warns INTEGER DEFAULT 3,
                allow_ai_reply INTEGER DEFAULT 1,
                allow_img_gen INTEGER DEFAULT 1
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS custom_rp (
                chat_id INTEGER,
                cmd TEXT,
                action_text TEXT,
                PRIMARY KEY (chat_id, cmd)
            )
        """)
        for col_sql in [
            "ALTER TABLE users ADD COLUMN bio TEXT DEFAULT 'Пока не заполнено'",
            "ALTER TABLE users ADD COLUMN pronouns TEXT DEFAULT 'Не указаны'",
            "ALTER TABLE users ADD COLUMN last_divorce_id INTEGER DEFAULT 0"
        ]:
            try:
                await db.execute(col_sql)
            except Exception:
                pass

        await db.commit()

async def get_free_emoji(db, chat_id: int) -> str:
    cur = await db.execute("SELECT emoji FROM users WHERE chat_id = ? AND emoji != ''", (chat_id,))
    used = {row[0] for row in await cur.fetchall()}
    available = [e for e in EMOJI_POOL if e not in used]
    if available:
        return random.choice(available)
    return random.choice(EMOJI_POOL)

async def get_chat_settings(chat_id: int) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM chat_settings WHERE chat_id = ?", (chat_id,))
        row = await cur.fetchone()
        if not row:
            await db.execute("INSERT OR IGNORE INTO chat_settings (chat_id) VALUES (?)", (chat_id,))
            await db.commit()
            return {"chat_id": chat_id, "lang": "ru", "max_warns": 3, "allow_ai_reply": 1, "allow_img_gen": 1}
        return dict(row)

async def update_chat_setting(chat_id: int, field: str, value):
    await get_chat_settings(chat_id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE chat_settings SET {field} = ? WHERE chat_id = ?", (value, chat_id))
        await db.commit()

async def track_user(user_id: int, chat_id: int, username: str, first_name: str, inc_msg: bool = True, toxic_delta: int = 0):
    now = int(time.time())
    t_struct = time.localtime(now)
    d_str = time.strftime("%Y-%m-%d", t_struct)
    w_str = time.strftime("%Y-%W", t_struct)
    m_str = time.strftime("%Y-%m", t_struct)
    y_str = time.strftime("%Y", t_struct)

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM users WHERE user_id = ? AND chat_id = ?", (user_id, chat_id))
        row = await cur.fetchone()
        if not row:
            em = await get_free_emoji(db, chat_id)
            await db.execute("""
                INSERT INTO users (user_id, chat_id, username, first_name, emoji, join_date, msg_day, msg_week, msg_month, msg_year, last_day, last_week, last_month, last_year, toxicity)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (user_id, chat_id, username or "", first_name or "Участник", em, now, 1 if inc_msg else 0, 1 if inc_msg else 0, 1 if inc_msg else 0, 1 if inc_msg else 0, d_str, w_str, m_str, y_str, max(0, toxic_delta)))
        else:
            u = dict(row)
            em = u["emoji"] if u["emoji"] else await get_free_emoji(db, chat_id)
            md = (u["msg_day"] if u["last_day"] == d_str else 0) + (1 if inc_msg else 0)
            mw = (u["msg_week"] if u["last_week"] == w_str else 0) + (1 if inc_msg else 0)
            mm = (u["msg_month"] if u["last_month"] == m_str else 0) + (1 if inc_msg else 0)
            my = (u["msg_year"] if u["last_year"] == y_str else 0) + (1 if inc_msg else 0)
            tox = max(0, min(100, u["toxicity"] + toxic_delta))
            await db.execute("""
                UPDATE users SET username=?, first_name=?, emoji=?, msg_day=?, msg_week=?, msg_month=?, msg_year=?,
                last_day=?, last_week=?, last_month=?, last_year=?, toxicity=?
                WHERE user_id=? AND chat_id=?
            """, (username or "", first_name or "Участник", em, md, mw, mm, my, d_str, w_str, m_str, y_str, tox, user_id, chat_id))
        await db.commit()

async def get_user(user_id: int, chat_id: int) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM users WHERE user_id = ? AND chat_id = ?", (user_id, chat_id))
        row = await cur.fetchone()
        return dict(row) if row else None

async def find_user_by_username(username: str, chat_id: int) -> dict | None:
    clean = username.lstrip("@").lower()
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM users WHERE LOWER(username) = ? AND chat_id = ?", (clean, chat_id))
        row = await cur.fetchone()
        return dict(row) if row else None

async def set_user_field(user_id: int, chat_id: int, field: str, value):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE users SET {field} = ? WHERE user_id = ? AND chat_id = ?", (value, user_id, chat_id))
        await db.commit()

async def try_set_emoji(user_id: int, chat_id: int, new_emoji: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT user_id FROM users WHERE chat_id = ? AND emoji = ? AND user_id != ?", (chat_id, new_emoji, user_id))
        taken = await cur.fetchone()
        if taken:
            return False
        await db.execute("UPDATE users SET emoji = ? WHERE user_id = ? AND chat_id = ?", (new_emoji, user_id, chat_id))
        await db.commit()
        return True

async def get_call_members(chat_id: int) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT user_id, first_name, emoji FROM users WHERE chat_id = ? AND in_call = 1", (chat_id,))
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

async def remove_user_from_chat(user_id: int, chat_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM users WHERE user_id = ? AND chat_id = ?", (user_id, chat_id))
        await db.commit()

async def add_warn(user_id: int, chat_id: int, reason: str, duration_sec: int | None = 604800) -> int:
    expires = int(time.time()) + duration_sec if duration_sec else 0
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO warns (user_id, chat_id, reason, expires_at) VALUES (?, ?, ?, ?)", (user_id, chat_id, reason, expires))
        await db.commit()
    return await get_active_warns_count(user_id, chat_id)

async def get_active_warns_count(user_id: int, chat_id: int) -> int:
    now = int(time.time())
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM warns WHERE expires_at > 0 AND expires_at <= ?", (now,))
        await db.commit()
        cur = await db.execute("SELECT COUNT(*) FROM warns WHERE user_id = ? AND chat_id = ?", (user_id, chat_id))
        row = await cur.fetchone()
        return row[0] if row else 0

async def clear_warns(user_id: int, chat_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM warns WHERE user_id = ? AND chat_id = ?", (user_id, chat_id))
        await db.commit()
async def add_custom_rp(chat_id: int, cmd: str, action_text: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR REPLACE INTO custom_rp (chat_id, cmd, action_text) VALUES (?, ?, ?)", (chat_id, cmd.lower(), action_text))
        await db.commit()

async def get_custom_rp(chat_id: int, cmd: str) -> str | None:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT action_text FROM custom_rp WHERE chat_id = ? AND cmd = ?", (chat_id, cmd.lower()))
        row = await cur.fetchone()
        return row[0] if row else None
async def add_child(parent_id: int, child_id: int, chat_id: int, child_type: str, child_name: str) -> bool:
    """Усыновление/удочерение ребёнка. Максимум 10 детей."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        
        # Получаем данные родителя
        cur = await db.execute("SELECT children FROM users WHERE user_id = ? AND chat_id = ?", (parent_id, chat_id))
        row = await cur.fetchone()
        if not row:
            return False
            
        # Парсим текущий список детей
        children_list = json.loads(row["children"] or "[]")
        
        # Проверяем лимит (максимум 10)
        if len(children_list) >= 10:
            return False
            
        # Проверяем, нет ли уже такого ребёнка
        for c in children_list:
            if c.get("id") == child_id:
                return False
                
        # Добавляем нового ребёнка
        children_list.append({
            "id": child_id,
            "child_name": child_name,
            "child_type": child_type
        })
        
        # Сохраняем обратно в базу
        await db.execute(
            "UPDATE users SET children = ? WHERE user_id = ? AND chat_id = ?", 
            (json.dumps(children_list, ensure_ascii=False), parent_id, chat_id)
        )
        await db.commit()
        return True

async def get_children(parent_id: int, chat_id: int) -> list[dict]:
    """Получение списка детей пользователя."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT children FROM users WHERE user_id = ? AND chat_id = ?", (parent_id, chat_id))
        row = await cur.fetchone()
        if not row:
            return []
        try:
            return json.loads(row["children"] or "[]")
        except Exception:
            return []
