import io, os, re, requests, emoji
from urllib.parse import quote
from babel import Locale
from PIL import Image, ImageDraw, ImageFont
from telebot import types

YEAR = "🎄 Итоги года"
FONT = os.environ.get("PREFIX", "/usr") + "/share/fonts/TTF/DejaVuSans-Bold.ttf"
QUESTIONS = [
 "🎧 Трек года: напиши главный трек 2026, который стоял на репите (исполнитель и название)",
 "✨ Вайб года: опиши свой 2026 одним словом или эмодзи",
 "🔋 Эмоция года: опиши свой год несколькими эмодзи",
 "🏆 Победа года: чем ты больше всего гордишься?",
 "📌 Событие года: момент 2026-го, который запомнится навсегда",
 "🛍 Главная покупка: на что ушло больше всего денег?",
 "😻 Человек года: напиши @username или имя того, кто сделал твой год.\n\nЕсли такого человека нет, нажми ❌ Пропустить",
 "🎮 Мем года: главный мем, фильм или игра года",
 "🤡 Фейл года: что пошло не по плану, но стало крутым опытом?",
 "🎯 Цель на 2027: чего хочешь больше всего в новом году?",
]
GOALS = ["Денег", "Любви", "Путешествий", "Спокойствия", "Успеха"]

# ---------- ФИЛЬТР ----------
BANNED = {
 "мат и оскорбления": r"ху[йяеёи]|пизд|[её]ба|бля|сук[аиу]\b|муда[кч]|мудил|п[ие]д[оа]?р|гандон|долбо[её]|шлюх|дебил|идиот|чмо|лох\b|уеб|выеб|заеб",
 "оскорбление веры": r"боженьк|(бог|аллах|христ|иисус)\w* +(лох|умер|сдох|туп)|сатан",
 "нацизм": r"фаши|нацис|нацизм|гитлер|свастик|зиг ?хайл|рейх|1488|heil|nazi",
 "терроризм": r"теракт|террор|игил|взорв|взрывчат|бомб",
 "запрещённые вещества": r"наркот|героин|кокаин|мефедрон|амфетамин|марихуан|гашиш|закладк|лсд\b|экстази|мдма|спайс",
 "страны": r"сша\b|рф\b|ссср|usa\b|америк|англи|британ|европ|росси|русск|рашк|укр\b|украин|белорус",
}
SKIP = {"того", "чил", "чили", "мал", "мала"}
countries, phrases = [], []
for lang in ("ru", "en"):
    for code, name in Locale(lang).territories.items():
        if not code.isalpha() or code in ("ZZ", "EZ", "QO"):
            continue
        n = name.lower().replace("ё", "е")
        if not n.isalpha():
            phrases.append(n)
            continue
        stem = re.sub("[аеиоуыэюяйь]+$", "", n) if lang == "ru" else n
        if len(stem) >= 5:
            countries.append(stem + r"\w*")
        else:
            countries.append(stem + "(а|я|и|ы|у|ю|е|ой|ей|ии|ию|ия)?" if lang == "ru" else stem)
COUNTRY = re.compile("|".join(countries))

def check(text):
    if re.search("[\U0001F1E6-\U0001F1FF\U000E0020-\U000E007F]|🏴|🏳|🎌|卐|卍", text):
        return "флаги и символику"
    t = text.lower().replace("ё", "е")
    for reason, rx in BANNED.items():
        if re.search(r"\b(" + rx.replace("ё", "е") + ")", t):
            return reason
    if any(w not in SKIP and COUNTRY.fullmatch(w) for w in re.findall(r"\w+", t)) or any(p in t for p in phrases):
        return "названия стран"

# ---------- КАРТОЧКА ----------
ROWS = [576, 680, 786, 890, 995, 1101, 1206, 1310, 1414, 1519]
LABEL_END = [353, 353, 410, 402, 432, 478, 420, 342, 363, 425]
COLORS = ["#ffd54a", "#7ff0ff", "#ffad7a"]  # топ 1, 2, 3
icons = {}

def icon(e, size):
    cp = [f"{ord(c):x}" for c in e]
    if "200d" not in cp:
        cp = [c for c in cp if c != "fe0f"]
    key = "-".join(cp)
    if key not in icons:
        r = requests.get(f"https://cdn.jsdelivr.net/gh/jdecked/twemoji@15.1.0/assets/72x72/{key}.png", timeout=10)
        r.raise_for_status()
        icons[key] = Image.open(io.BytesIO(r.content)).convert("RGBA")
    return icons[key].resize((size, size))

def tokens(s):
    found = {x["match_start"]: x["emoji"] for x in emoji.emoji_list(s)}
    i = 0
    while i < len(s):
        t = found.get(i, s[i])
        yield t
        i += len(t)

def wrap(text, font, size, width):
    lines, cur, w = [], "", 0
    for word in re.split("( )", text):
        ww = sum(size if emoji.is_emoji(t) else font.getlength(t) for t in tokens(word))
        if w + ww <= width:
            cur, w = cur + word, w + ww
        elif ww <= width:
            lines.append(cur.strip()); cur, w = word.lstrip(), ww
        else:  # очень длинное слово режем по символам
            for t in tokens(word):
                cw = size if emoji.is_emoji(t) else font.getlength(t)
                if w + cw > width:
                    lines.append(cur.strip()); cur, w = "", 0
                cur, w = cur + t, w + cw
    lines.append(cur.strip())
    return [x for x in lines if x]

def draw_card(template, answers):
    im = template.copy()
    skipped = answers[6] is None
    ends = LABEL_END[:]
    if skipped:  # убираем 7-ю строку, остальные поднимаем
        for i in (6, 7, 8):
            src = template.crop((140, ROWS[i+1]-48, 914, ROWS[i+1]+48))
            im.paste(src, (140, ROWS[i]-48))
        answers = answers[:6] + answers[7:]
        ends = LABEL_END[:6] + LABEL_END[7:]
    d = ImageDraw.Draw(im)
    if skipped:
        d.rounded_rectangle((28, 1470, 912, 1565), 22, fill="#0b3fa8", outline="#6fc3ff", width=4)
        d.text((470, 1518), "С Новым годом!", font=ImageFont.truetype(FONT, 40), fill="white", anchor="mm")
    for i, text in enumerate(answers):
        x, width = ends[i] + 16, 890 - ends[i] - 16
        for size in range(32, 17, -2):
            font = ImageFont.truetype(FONT, size)
            lines = wrap(text, font, size, width)
            if len(lines) <= 2:
                break
        y = ROWS[i] - (len(lines) - 1) * (size + 6) // 2
        for line in lines:
            cx = x
            for t in tokens(line):
                if emoji.is_emoji(t):
                    try:
                        pic = icon(t, size)
                        im.paste(pic, (int(cx), y - size // 2), pic)
                    except Exception:
                        pass
                    cx += size
                else:
                    d.text((cx, y), t, font=font, fill=COLORS[i] if i < 3 else "white", anchor="lm")
                    cx += font.getlength(t)
            y += size + 6
    return im

# ---------- БОТ ----------
def setup(bot, pages, waiting):
    state = {}
    raw = requests.get(pages + "template.jpg", timeout=30)
    raw.raise_for_status()
    template = Image.open(io.BytesIO(raw.content)).convert("RGB")

    def ask(uid):
        n = len(state[uid])
        kb = types.InlineKeyboardMarkup(row_width=2)
        if n == 6:
            kb.add(types.InlineKeyboardButton("❌ Пропустить", callback_data="y:skip:6"))
        if n == 9:
            kb.add(*[types.InlineKeyboardButton(g, callback_data=f"y:goal:{g}") for g in GOALS])
        bot.send_message(uid, f"❄️ Вопрос {n+1} из 10\n\n{QUESTIONS[n]}\n\n✍️ До 25 символов", reply_markup=kb)

    def finish(uid):
        answers = state.pop(uid)
        bot.send_message(uid, "🎁 Рисую твою карточку...")
        out = io.BytesIO()
        draw_card(template, answers).save(out, "JPEG", quality=95)
        data = out.getvalue()
        kb = None
        try:
            r = requests.post("https://litterbox.catbox.moe/resources/internals/api.php",
                data={"reqtype": "fileupload", "time": "72h"},
                files={"fileToUpload": ("card.jpg", data, "image/jpeg")}, timeout=60)
            r.raise_for_status()
            cap = "Поделись итогами года 2027! 🎄"
            if answers[6]:
                cap += f"\nТы – мой человек года 😻 {answers[6]}"
            cap += f"\nhttps://t.me/{bot.get_me().username}"
            url = f"{pages}year.html?img={quote(r.text.strip(), safe='')}&cap={quote(cap, safe='')}"
            kb = types.InlineKeyboardMarkup()
            kb.add(types.InlineKeyboardButton("🔥 Выложить историю", web_app=types.WebAppInfo(url)))
        except Exception as e:
            print("Ошибка загрузки карточки:", e)
        bot.send_photo(uid, data, caption="🎄 Твои итоги года готовы!", reply_markup=kb)

    def answer(uid, text):
        state[uid].append(text)
        if len(state[uid]) < 10:
            ask(uid)
        else:
            finish(uid)

    def wants(m):
        uid = m.from_user.id
        if m.text == YEAR:
            return True
        if m.text.startswith(("/", "💬", "❓", "📨", "🔙")):
            state.pop(uid, None)
        return uid in state

    @bot.message_handler(content_types=["text"], func=wants)
    def on_text(m):
        uid = m.from_user.id
        if m.text == YEAR:
            waiting.pop(uid, None)
            state.pop(uid, None)
            kb = types.InlineKeyboardMarkup()
            kb.add(types.InlineKeyboardButton("🚀 Начать", callback_data="y:start:"))
            bot.send_photo(uid, raw.content, parse_mode="HTML", reply_markup=kb,
                caption="🎄 <b>Твои итоги 2026 года</b> ✨\n\nОтветь на 10 вопросов и получи новогоднюю карточку.\n\n<blockquote>Поделись своими итогами года с друзьями 👇</blockquote>")
            return
        text = " ".join(m.text.split())
        limit = 33 if len(state[uid]) == 6 and text.startswith("@") else 25
        if len(text) > limit:
            bot.send_message(uid, f"✂️ Слишком длинно: {len(text)} из {limit}. Напиши короче.")
        elif check(text):
            bot.send_message(uid, f"🚫 Нельзя писать: {check(text)}. Напиши по-другому.")
        else:
            answer(uid, text)

    @bot.callback_query_handler(func=lambda c: c.data.startswith("y:"))
    def on_button(c):
        uid = c.from_user.id
        _, action, value = c.data.split(":", 2)
        bot.answer_callback_query(c.id)
        if action == "start":
            state[uid] = []
            ask(uid)
        elif uid in state and action == "skip" and len(state[uid]) == 6:
            answer(uid, None)
        elif uid in state and action == "goal" and len(state[uid]) == 9:
            answer(uid, value)
