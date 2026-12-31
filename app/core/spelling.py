"""Misspelled country and city names, put right by code.

Only a near miss is changed, and the person is told what it was read as. A
word that is itself a country or an ordinary word is never changed: Austria
must not become Australia.
"""

import re

from app.core.vocabulary import CITIES, PLACE_ALIASES

# Countries we do not hold, several of them one or two letters from one we do.
_OTHER_COUNTRIES = """
afghanistan albania algeria andorra angola argentina armenia austria azerbaijan
bahamas bahrain bangladesh barbados belarus belize benin bhutan bolivia bosnia
botswana brazil brunei bulgaria burundi cambodia cameroon chad chile china
colombia comoros congo croatia cuba cyprus czechia djibouti dominica ecuador
egypt eritrea estonia eswatini ethiopia fiji gabon gambia georgia ghana greece
grenada guatemala guinea guyana haiti honduras hungary iceland india indonesia
iran iraq israel italy jamaica jordan kazakhstan kenya kiribati korea kosovo
kuwait kyrgyzstan laos latvia lebanon lesotho liberia libya liechtenstein
lithuania macau madagascar malawi malaysia maldives mali malta mauritania
mauritius mexico moldova monaco mongolia montenegro morocco mozambique myanmar
namibia nauru nepal nicaragua niger nigeria oman pakistan palau palestine
panama paraguay peru philippines portugal qatar romania russia rwanda samoa
senegal serbia seychelles slovakia slovenia somalia sudan suriname sweden syria
tajikistan tanzania thailand togo tonga tunisia turkey turkmenistan tuvalu
uganda ukraine uruguay uzbekistan vanuatu venezuela vietnam yemen zambia
zimbabwe
"""
# Ordinary words one letter from a name.
_ORDINARY = """
parts pairs pars bern born berlins polish danish german germane france frances
franca japed japes lions londoner lyons pert perch berth paris parish dubbin
dublins tokyos ottawas austral bagel basal base based bases basil brushes
fiance fiancee franc francs franco genera mongrel munch settle settles
"""
_PROTECTED = frozenset(f"{_OTHER_COUNTRIES} {_ORDINARY}".split()) | frozenset(
    word.lower() for words in PLACE_ALIASES.values() for name in words
    for word in name.split())

_NAMES = tuple(dict.fromkeys(
    [*PLACE_ALIASES, "Hong Kong", "Luxembourg",
     *(city for cities in CITIES.values() for city in cities)]))
_WORD = re.compile(r"[A-Za-z]+")


def _distance(a: str, b: str) -> int:
    """Letters added, dropped, changed or swapped with the next one."""
    rows = [list(range(len(b) + 1))]
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            best = min(rows[i - 1][j] + 1, row[j - 1] + 1,
                       rows[i - 1][j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                best = min(best, rows[i - 2][j - 2] + 1)
            row.append(best)
        rows.append(row)
    return rows[-1][-1]


def meant(typed: str) -> str | None:
    """The one name that typed is a near miss for, if there is exactly one."""
    word = typed.lower()
    if len(word) < 4 or word in _PROTECTED:
        return None
    near = []
    for name in _NAMES:
        target = name.lower()
        allowed = 2 if len(target) >= 8 else 1
        if word == target:
            return None
        # Short names and first letters are left alone: too easy to get wrong.
        if len(target) >= 5 and word[0] == target[0]:
            if (apart := _distance(word, target)) <= allowed:
                near.append((apart, name))
    near.sort()
    if not near or (len(near) > 1 and near[1][0] == near[0][0]):
        return None
    return near[0][1]


def correct(text: str) -> tuple[str, tuple[tuple[str, str], ...]]:
    """The text with near misses put right, and (typed, meant) for each."""
    changed = []
    # Names of two words first, such as "New Zeland".
    for size in (2, 1):
        words = list(_WORD.finditer(text))
        for start in range(len(words) - size, -1, -1):
            span = text[words[start].start():words[start + size - 1].end()]
            if size == 2 and not re.fullmatch(r"[A-Za-z]+ [A-Za-z]+", span):
                continue
            name = meant(span)
            if name and len(name.split()) == size:
                text = (text[:words[start].start()] + name
                        + text[words[start + size - 1].end():])
                changed.append((span, name))
    return text, tuple(reversed(changed))
