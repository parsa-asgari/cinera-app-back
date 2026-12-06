"""Latin URL slugs from (often Persian) titles."""

import re
import secrets
import unicodedata

PERSIAN_TO_LATIN = {
    "ا": "a", "آ": "a", "أ": "a", "إ": "e", "ب": "b", "پ": "p", "ت": "t", "ث": "s",
    "ج": "j", "چ": "ch", "ح": "h", "خ": "kh", "د": "d", "ذ": "z", "ر": "r", "ز": "z",
    "ژ": "zh", "س": "s", "ش": "sh", "ص": "s", "ض": "z", "ط": "t", "ظ": "z", "ع": "",
    "غ": "gh", "ف": "f", "ق": "gh", "ک": "k", "ك": "k", "گ": "g", "ل": "l", "م": "m",
    "ن": "n", "و": "v", "ؤ": "o", "ه": "h", "ة": "h", "ی": "y", "ي": "y", "ئ": "y",
    "ء": "", "‌": "",  # zero-width non-joiner keeps a word together
}  # fmt: skip
DIGITS = {
    **{chr(0x06F0 + i): str(i) for i in range(10)},
    **{chr(0x0660 + i): str(i) for i in range(10)},
}
MAX_SLUG = 80


def slugify(title: str) -> str:
    """Transliterate Persian, strip accents, keep [a-z0-9-]; falls back to a short random id."""
    text = "".join(PERSIAN_TO_LATIN.get(ch, DIGITS.get(ch, ch)) for ch in title)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:MAX_SLUG].strip("-")
    return slug or secrets.token_hex(4)


def unique_slug(base: str, taken: set[str]) -> str:
    if base not in taken:
        return base
    n = 2
    while f"{base}-{n}" in taken:
        n += 1
    return f"{base}-{n}"
