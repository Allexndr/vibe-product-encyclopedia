"""Patterns that must never reach the public repository."""
import re

PATTERNS = {
    "phone": r"(?<![\w.])(?:\+7|8)[\s\-()]{0,2}7\d{2}[\s\-()]{0,2}\d{3}[\s\-]?\d{2}[\s\-]?\d{2}(?!\d)",
    "intl-phone": r"(?<![\w.])\+\d{10,14}(?!\d)",
    "email": r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}",
    "id-number": r"(?<![\w./=-])\d{12}(?![\w./-])",
    "bank-account": r"\bKZ\d{5}[A-Z0-9]{13}\b",
    "card": r"(?<![\w-])(?:\d{4}[ -]){3}\d{4}(?![\w-])",
    "api-key": r"sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{40,}|AIza[\w-]{35}|AKIA[A-Z0-9]{16}|ms_vibe_[A-Za-z0-9]{12,}|xox[abp]-[\w-]{10,}",
    "bot-token": r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b",
    "private-key": r"BEGIN [A-Z ]*PRIVATE KEY",
}
_COMPILED = {name: re.compile(p) for name, p in PATTERNS.items()}


def findings(text: str) -> list[str]:
    """Names of the patterns found in the text. The matched values are not returned."""
    return [name for name, rx in _COMPILED.items() if rx.search(text)]
