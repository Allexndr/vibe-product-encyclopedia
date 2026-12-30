"""Patterns that must never reach the public repository."""
import re

PATTERNS = {
    "phone": r"(?<![\w.])(?:\+7|8)[\s\-()]{0,2}\d{3}[\s\-()]{0,2}\d{3}[\s\-]?\d{2}[\s\-]?\d{2}(?!\d)",
    "intl-phone": r"(?<![\w.])\+\d{1,3}(?:[\s\-()]{0,2}\d){8,12}(?!\d)",
    "bare-phone": r"(?<![\w./-])77[04-7]\d{8}(?![\w./-])",
    "email": r"(?<![\w.+-])(?!git@)[\w.+-]+@[\w-]+\.(?!(?:png|jpe?g|gif|svg|webp)\b)[A-Za-z]{2,}",
    # Kazakh IIN and BIN both start with a year and a real month.
    "id-number": r"(?<![\w/-])\d{2}(?:0[1-9]|1[0-2])\d{8}(?![\w/-])",
    "bank-account": r"\bKZ\d{5}[A-Z0-9]{13}\b",
    "api-key": r"(?<![A-Za-z0-9_-])(?:sk-[A-Za-z0-9_-]{20,}|sk_live_\w{16,}|hf_[A-Za-z0-9]{28,}|glpat-[\w-]{20,}|"
               r"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{40,}|AIza[\w-]{35}|AKIA[A-Z0-9]{16}|"
               r"ms_vibe_[A-Za-z0-9]{12,}|xox[abp]-[\w-]{10,})",
    "jwt": r"eyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]{10,}",
    "bot-token": r"(?<!\d)\d{8,10}:[A-Za-z0-9_-]{35}(?![A-Za-z0-9_-])",
    "private-key": r"BEGIN [A-Z ]*PRIVATE KEY",
}
_COMPILED = {name: re.compile(p) for name, p in PATTERNS.items()}
_CARD = re.compile(r"(?<![\w./-])(?=4|5[1-5]|2[2-7]|6)(?:\d[ -]?){15}\d(?![\w/-])")


def _luhn(number: str) -> bool:
    digits = [int(c) for c in number if c.isdigit()][::-1]
    return sum(d if i % 2 == 0 else (d * 2 - 9 if d > 4 else d * 2) for i, d in enumerate(digits)) % 10 == 0


def findings(text: str) -> list[str]:
    """Names of the patterns found in the text. The matched values are not returned."""
    found = [name for name, rx in _COMPILED.items() if rx.search(text)]
    if any(_luhn(m.group()) for m in _CARD.finditer(text)):
        found.append("card")
    return found
