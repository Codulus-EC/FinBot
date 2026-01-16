import re
from dataclasses import dataclass
from typing import Optional

@dataclass
class ParsedExpense:
    amount: int
    category: str
    comment: Optional[str]

_RE = re.compile(r"^\s*([+-]?\d{1,9})\s+(.+?)\s*$")

def parse_expense(text: str) -> Optional[ParsedExpense]:
    """
    Понимает:
      "350 такси"
      "-1200 продукты ужин"
    Правила:
      - категория = первое слово после суммы
      - остальное = комментарий
    """
    m = _RE.match(text)
    if not m:
        return None

    amount = int(m.group(1))
    tail = m.group(2).strip()
    if not tail:
        return None

    parts = tail.split()
    category = parts[0].lower()
    comment = " ".join(parts[1:]).strip() if len(parts) > 1 else None
    return ParsedExpense(amount=amount, category=category, comment=comment or None)
