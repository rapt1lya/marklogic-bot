"""Справочник для предварительной проверки ТН ВЭД ЕАЭС в России."""
from dataclasses import dataclass
from enum import StrEnum
import re


OFFICIAL_CHECKER = "https://xn--80ajghhoc2aj1c8b.xn--p1ai/checking_codes/"
COSMETICS_LAW = (
    "https://www.kontur-extern.ru/info/normativ/document/1/"
    "509079-postanovlenie-pravitelstva-rf-ot-30-11-2024-n-1681"
)
PERFUME_LAW = "https://base.garant.ru/73367443/"
RULES_REVIEWED_ON = "15.12.2026"
MAX_CODES = 20


class Status(StrEnum):
    LISTED = "Код в перечне"
    CONDITIONAL = "Нужно уточнить характеристики"
    EXCLUDED = "Код исключён из этой категории"
    PARTIAL = "Нужен полный код"
    UNKNOWN = "В базе пилота нет такого кода"


@dataclass(frozen=True)
class Rule:
    law: str
    url: str
    start: str
    verification: str


@dataclass(frozen=True)
class Group:
    title: str
    rule: Rule
    codes: tuple[str, ...]


@dataclass(frozen=True)
class Result:
    code: str
    status: Status
    group: Group | None = None
    detail: str = ""


COSMETICS_CHECK = (
    "Сверьте назначение, ОКПД2 и потребительскую упаковку, включая объём или массу. "
    "Для остатков проверьте дату выпуска или ввоза и срок годности. "
    "Исключения описаны в п. 3 Правил, остатки — в п. 6 постановления."
)
MAY_RULE = Rule("ПП РФ № 1681, подп. «а» п. 3", COSMETICS_LAW, "01.05.2025", COSMETICS_CHECK)
JULY_RULE = Rule("ПП РФ № 1681, подп. «б» п. 3", COSMETICS_LAW, "01.07.2025", COSMETICS_CHECK)
OCTOBER_RULE = Rule("ПП РФ № 1681, подп. «в» п. 3", COSMETICS_LAW, "01.10.2025", COSMETICS_CHECK)

GROUPS = (
    Group(
        "Духи и туалетная вода",
        Rule(
            "ПП РФ № 1957, подп. «д» п. 2 и п. 2 Правил",
            PERFUME_LAW,
            "01.10.2020",
            "Сверьте ОКПД2 (группа 20.42.11). Для образцов уточните назначение, "
            "продажу потребителю и объём. Для продаваемых образцов предусмотрено "
            "исключение при объёме до 3 мл включительно.",
        ),
        ("3303001000", "3303009000"),
    ),
    Group(
        "Декоративная косметика и уход за кожей",
        OCTOBER_RULE,
        ("3304100000", "3304200000", "3304300000", "3304910000", "3304990000"),
    ),
    Group(
        "Средства для волос",
        JULY_RULE,
        ("3305100000", "3305200000", "3305300000", "3305900001", "3305900009"),
    ),
    Group(
        "Средства для гигиены полости рта",
        OCTOBER_RULE,
        ("3306100000", "3306200000", "3306900000"),
    ),
    Group(
        "Средства для бритья, дезодоранты и прочие туалетные средства",
        JULY_RULE,
        (
            "3307100000", "3307200000", "3307300000", "3307410000",
            "3307490000", "3307900001", "3307900002", "3307900008",
        ),
    ),
    Group(
        "Мыло и средства для мытья кожи",
        MAY_RULE,
        ("3401110001", "3401110009", "3401190000", "3401201000", "3401209000", "3401300000"),
    ),
    Group("Моющие и чистящие средства", MAY_RULE, ("3402500000", "3405400000")),
    Group(
        "Бритвы, лезвия и части бритв",
        Rule(
            "ПП РФ № 1681, подп. «в(1)» п. 3",
            COSMETICS_LAW,
            "01.12.2025",
            "Сверьте назначение, ОКПД2 и потребительскую упаковку. Для остатков "
            "и передачи сведений об обороте действуют отдельные сроки.",
        ),
        ("8212101000", "8212109000", "8212200000", "8212900000"),
    ),
)

EXCLUDED = frozenset({"3306200000", "3307410000", "3307900001", "3307900002"})
CONDITIONAL = {
    "3304990000": (
        "Уточните, предназначено ли средство для гигиены рук и заявлено ли "
        "антимикробное действие на потребительской упаковке. При сочетании этих "
        "признаков действует исключение из этой категории постановления."
    ),
    "3307900008": (
        "Уточните назначение товара и ОКПД2. По этому коду могут классифицироваться "
        "товары разного назначения. Сверьте применимую категорию."
    ),
}
GROUP_BY_CODE = {code: group for group in GROUPS for code in group.codes}
CODE_FORMAT = re.compile(r"[0-9]+(?:[ \t\u00a0\u202f]+[0-9]+)*")


def normalize_code(value: str) -> str | None:
    value = value.strip()
    if not CODE_FORMAT.fullmatch(value):
        return None
    code = "".join(value.split())
    return code if 4 <= len(code) <= 10 else None


def lookup(code: str) -> Result:
    if len(code) < 10:
        candidates = tuple(group for group in GROUPS if any(
            full_code.startswith(code) for full_code in group.codes
        ))
        group = candidates[0] if len(candidates) == 1 else None
        return Result(code, Status.PARTIAL, group)

    group = GROUP_BY_CODE.get(code)
    if group is None:
        return Result(code, Status.UNKNOWN)
    if code in EXCLUDED:
        return Result(
            code, Status.EXCLUDED, group,
            "Исключение относится к указанной категории ПП РФ № 1681. "
            "Перед решением проверьте применимость других правил по описанию товара.",
        )
    if detail := CONDITIONAL.get(code):
        return Result(code, Status.CONDITIONAL, group, detail)
    return Result(code, Status.LISTED, group)
