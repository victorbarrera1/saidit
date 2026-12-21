"""Small, deterministic text helpers for English and Spanish meeting talk."""

from __future__ import annotations

import re
import unicodedata

STOPWORDS = set(
    """
a about above after again all also am an and any are as at be because been before being below between both
but by can could did do does doing done down during each few for from further get gets got had has have
having he her here hers him his how i if in into is it its itself just let lets me more most my no nor not
now of off on once only or other our ours out over own same she should so some such than that the their
them then there these they this those through to too under until up very was we were what when where which
while who whom why will with would you your yours yeah yes okay ok um uh uhm hmm like well right really
actually basically gonna wanna kind sort thing things think going go said say says mean also maybe sure
oh guess know need needs one two
el la los las un una unos unas y o u de del al a en con por para que se lo le les su sus es son fue era
ser estar esta este esto estos estas eso ese esa como mas pero si no ya muy tambien hay me mi mis te tu
tus nos nuestro nuestra vamos va bueno entonces osea pues eh este vale ok
ill im ive id youre youll youve weve were theyre dont doesnt didnt cant wont isnt arent wasnt thats theres
whats lets gotta
""".split()
)

# words that summaries use about a meeting but people rarely say in it
SUMMARY_WORDS = set(
    """
team group everyone attendees participant participants meeting discussion discuss discussed confirm confirmed
mention mentioned note noted point pointed suggest suggested propose proposed review reviewed talk talked
thought believe believed argue argued explain explained state stated add added agree agreed decide decided
conclude concluded raise raised highlight highlighted express expressed emphasize emphasized also overall
equipo grupo reunion discutio menciono senalo propuso comento acordo decidio
""".split()
)

NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "hundred": 100, "thousand": 1000, "half": 0.5,
    "cero": 0, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8,
    "nueve": 9, "diez": 10, "once": 11, "doce": 12, "quince": 15, "veinte": 20, "treinta": 30, "cuarenta": 40,
    "cincuenta": 50, "cien": 100, "cientos": 100, "mil": 1000, "medio": 0.5, "media": 0.5,
}  # fmt: skip

WEEKDAYS = {
    "monday": "mon", "tuesday": "tue", "wednesday": "wed", "thursday": "thu", "friday": "fri",
    "saturday": "sat", "sunday": "sun", "mon": "mon", "tue": "tue", "tues": "tue", "wed": "wed",
    "thu": "thu", "thurs": "thu", "fri": "fri",
    "lunes": "mon", "martes": "tue", "miercoles": "wed", "jueves": "thu", "viernes": "fri",
    "sabado": "sat", "domingo": "sun",
}  # fmt: skip

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12, "jan": 1, "feb": 2, "mar": 3, "apr": 4,
    "jun": 6, "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}  # fmt: skip

RELATIVE = {
    "today": "today", "tonight": "today", "eod": "today", "hoy": "today",
    "tomorrow": "tomorrow", "manana": "tomorrow",
    "next week": "next-week", "proxima semana": "next-week", "semana que viene": "next-week",
    "end of the week": "end-week", "end of week": "end-week", "eow": "end-week", "fin de semana": "end-week",
    "end of the month": "end-month", "end of month": "end-month", "fin de mes": "end-month",
    "next month": "next-month", "proximo mes": "next-month", "mes que viene": "next-month",
    "next quarter": "next-quarter", "proximo trimestre": "next-quarter",
}  # fmt: skip

WORD = re.compile(r"[a-z0-9]+(?:[.,'][a-z0-9]+)*")
NUMBER = re.compile(r"(?<![\w.])[$€£]?\s?(\d+(?:[.,]\d+)*)\s?(k|m|mm|%|percent|por ciento)?(?![\w])", re.I)


def fold(text: str) -> str:
    """Lowercase and strip accents: 'Miércoles' -> 'miercoles'."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.lower().replace("’", "'")


def stem(word: str) -> str:
    """A light stemmer: enough to match 'shipping', 'ships' and 'shipped'."""
    if word.isdigit() or len(word) <= 3:
        return word
    for suffix in ("ities", "ity", "ations", "ation", "aciones", "acion", "ments", "ment", "iendo", "ando", "ings", "ing",
                   "edly", "ies", "ied", "es", "ed", "ly", "s", "e", "a", "o"):  # fmt: skip
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)]
            break
    if len(word) > 3 and word[-1] == word[-2] and word[-1] not in "aeiou":
        word = word[:-1]
    return word


SPELLED = re.compile(r"\b(?:[a-z]_){2,}")


def words(text: str) -> list[str]:
    folded = SPELLED.sub(lambda m: m.group(0).replace("_", ""), fold(text))  # D_V_D_ -> dvd
    return [w.replace(",", "").replace("'", "") for w in WORD.findall(folded)]


def number_tokens(text: str) -> list[str]:
    """Numbers as matchable tokens, so '22 euros' meets 'twenty two'."""
    return [f"#{v:g}" for v in sorted(numbers(text))]


def tokens(text: str, summary: bool = False) -> list[str]:
    """Content words, stemmed, without stopwords or number words.

    With summary=True, words like "discussed" or "the team" that notes use
    about a meeting are dropped too.
    """
    out = []
    for w in words(text):
        if w in STOPWORDS or w in NUMBER_WORDS or (summary and w in SUMMARY_WORDS):
            continue
        if len(w) == 1 and not w.isdigit():
            continue
        out.append(stem(w))
    return out


def _to_float(raw: str) -> float | None:
    raw = raw.strip()
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", raw):
        raw = raw.replace(",", "")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", raw):
        raw = raw.replace(".", "").replace(",", ".")
    else:
        raw = raw.replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


def numbers(text: str) -> set[float]:
    """Numbers said or written: '$5,000', '5k', '20%', 'twenty', 'tres mil'."""
    found: set[float] = set()
    folded = fold(text)
    # times like 10:30 are dates/times, not quantities
    cleaned = re.sub(r"\b\d{1,2}:\d{2}\b", " ", folded)
    # dates like 12/03 or 2026-03-12 are dates too
    cleaned = re.sub(r"\b\d{1,4}[/-]\d{1,2}(?:[/-]\d{1,4})?\b", " ", cleaned)
    for match in NUMBER.finditer(cleaned):
        value = _to_float(match.group(1))
        if value is None:
            continue
        unit = (match.group(2) or "").lower()
        if unit == "k":
            value *= 1000
        elif unit in ("m", "mm"):
            value *= 1_000_000
        found.add(value)
    seq = words(text)
    i = 0
    while i < len(seq):
        if seq[i] in NUMBER_WORDS and seq[i] not in ("one", "uno", "una", "half", "media", "medio"):
            value = NUMBER_WORDS[seq[i]]
            j = i + 1
            while j < len(seq) and seq[j] in NUMBER_WORDS:
                nxt = NUMBER_WORDS[seq[j]]
                if nxt in (100, 1000):
                    value *= nxt
                elif value >= 20 and value % 10 == 0 and nxt < 10 or value >= 100 and nxt < value:
                    value += nxt  # twenty two, three hundred twenty
                else:
                    break  # "twelve fifty" is two numbers, not 62
                j += 1
            found.add(float(value))
            if j < len(seq) and seq[j] in ("k", "thousand", "mil"):
                found.add(float(value) * 1000)
            i = j
        else:
            i += 1
    # a plain year like 2026 is usually a date, keep it but it rarely matters
    return found


def dates(text: str) -> set[str]:
    """Normalized date mentions: weekdays, months, relative words."""
    folded = " " + " ".join(words(text)) + " "
    found: set[str] = set()
    for word, key in WEEKDAYS.items():
        if f" {word} " in folded:
            found.add(key)
    for word, month in MONTHS.items():
        if word == "may" and not re.search(r"\bmay\s+\d", folded):
            continue  # 'may' is usually the verb
        if word in ("mar", "jun", "jul", "oct", "nov", "dec", "sep") and not re.search(
            rf"\b{word}\s+\d", folded
        ):
            continue
        if f" {word} " in folded:
            found.add(f"month-{month}")
    for phrase, key in RELATIVE.items():
        if f" {phrase} " in folded:
            found.add(key)
    for m in re.finditer(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-]\d{2,4})?\b", fold(text)):
        found.add(f"date-{int(m.group(1))}-{int(m.group(2))}")
    return found
