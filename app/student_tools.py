"""Student-life tools: living-cost calculator, school finder, savings hub.

Data sources
------------
- Regional rent / food / total spend: JASSO 「令和5年度 私費外国人留学生生活実態調査」
  (published 2024-10, revised 2026-09). Regional rent and food are averages over
  all respondents (incl. people paying 0), rounded to ¥1,000.
- Other monthly items (utilities, commute, insurance/medical, hobby, other daily):
  JASSO national averages among students who pay that item.
- Tuition: JP Campus school/university markdown (courses.total_fees, tuition).
"""
from __future__ import annotations

import glob
import os
import re
from functools import lru_cache
from typing import Any

import frontmatter

from app.utils import CONTENT_DIR, load_guides

JASSO_SOURCE = {
    "name": "JASSO 2023 International Student Living Survey (私費外国人留学生生活実態調査)",
    "name_kr": "JASSO 2023년도 사비 외국인 유학생 생활실태조사",
    "url": "https://www.studyinjapan.go.jp/ja/_mt/2026/09/re_Seikatsu2023zittai.pdf",
}

# key, label_en, label_kr, rent, food, jasso_total (incl. tuition share)
REGIONS: list[dict[str, Any]] = [
    {"key": "tokyo", "en": "Tokyo", "kr": "도쿄", "rent": 57000, "food": 37000, "total": 199000},
    {"key": "kanto", "en": "Kanto (outside Tokyo)", "kr": "간토 (도쿄 외)", "rent": 51000, "food": 36000, "total": 193000},
    {"key": "kinki", "en": "Kansai (Osaka, Kyoto, Kobe)", "kr": "간사이 (오사카·교토·고베)", "rent": 40000, "food": 32000, "total": 168000},
    {"key": "chubu", "en": "Chubu (Nagoya)", "kr": "주부 (나고야)", "rent": 30000, "food": 30000, "total": 146000},
    {"key": "kyushu", "en": "Kyushu (Fukuoka)", "kr": "규슈 (후쿠오카)", "rent": 29000, "food": 27000, "total": 142000},
    {"key": "hokkaido", "en": "Hokkaido (Sapporo)", "kr": "홋카이도 (삿포로)", "rent": 34000, "food": 29000, "total": 146000},
    {"key": "tohoku", "en": "Tohoku (Sendai)", "kr": "도호쿠 (센다이)", "rent": 26000, "food": 27000, "total": 133000},
    {"key": "chugoku", "en": "Chugoku (Hiroshima, Okayama)", "kr": "주고쿠 (히로시마·오카야마)", "rent": 26000, "food": 29000, "total": 144000},
    {"key": "shikoku", "en": "Shikoku", "kr": "시코쿠", "rent": 27000, "food": 28000, "total": 133000},
]
REGION_KEYS = [r["key"] for r in REGIONS]

# National averages among students who pay the item (JASSO 2023, table 7-5).
FIXED_ITEMS: list[dict[str, Any]] = [
    {"key": "utilities", "en": "Electricity, gas & water", "kr": "전기·가스·수도", "yen": 9000},
    {"key": "commute", "en": "Commute", "kr": "통학 교통비", "yen": 8000},
    {"key": "health", "en": "Insurance & medical", "kr": "보험·의료비", "yen": 4000},
    {"key": "hobby", "en": "Hobbies & going out", "kr": "취미·여가", "yen": 13000},
    {"key": "other", "en": "Other daily costs (phone, toiletries…)", "kr": "기타 생활비 (휴대폰·생활용품 등)", "yen": 14000},
]

# Rough multipliers on the regional food average (estimate, shown as such).
FOOD_STYLES = [
    {"key": "cook", "en": "Mostly cook at home", "kr": "주로 자취 요리", "factor": 0.8},
    {"key": "mixed", "en": "Mix of cooking and eating out", "kr": "요리와 외식 반반", "factor": 1.0},
    {"key": "out", "en": "Mostly eat out / konbini", "kr": "주로 외식·편의점", "factor": 1.3},
]

_PREF_REGION: list[tuple[str, tuple[str, ...]]] = [
    ("tokyo", ("東京", "Tokyo", "tokyo", "도쿄")),
    ("kanto", ("神奈川", "Kanagawa", "Yokohama", "Kawasaki", "埼玉", "Saitama", "千葉", "Chiba",
               "茨城", "Ibaraki", "栃木", "Tochigi", "群馬", "Gunma", "山梨", "Yamanashi")),
    ("kinki", ("大阪", "Osaka", "京都", "Kyoto", "兵庫", "Hyogo", "Kobe", "神戸", "奈良", "Nara",
               "滋賀", "Shiga", "和歌山", "Wakayama", "三重", "Mie")),
    ("chubu", ("愛知", "Aichi", "名古屋", "Nagoya", "静岡", "Shizuoka", "岐阜", "Gifu", "長野", "Nagano",
               "新潟", "Niigata", "富山", "Toyama", "石川", "Ishikawa", "金沢", "Kanazawa", "福井", "Fukui")),
    ("kyushu", ("福岡", "Fukuoka", "佐賀", "Saga", "長崎", "Nagasaki", "熊本", "Kumamoto", "大分", "Oita",
                "宮崎", "Miyazaki", "鹿児島", "Kagoshima", "沖縄", "Okinawa")),
    ("hokkaido", ("北海道", "Hokkaido", "Sapporo", "札幌")),
    ("tohoku", ("宮城", "Miyagi", "Sendai", "仙台", "青森", "Aomori", "岩手", "Iwate", "秋田", "Akita",
                "山形", "Yamagata", "福島", "Fukushima")),
    ("chugoku", ("広島", "Hiroshima", "岡山", "Okayama", "山口", "Yamaguchi", "鳥取", "Tottori", "島根", "Shimane")),
    ("shikoku", ("徳島", "Tokushima", "香川", "Kagawa", "愛媛", "Ehime", "高知", "Kochi")),
]


def region_for_address(address: str | None) -> str | None:
    text = address or ""
    # Tokyo first: 「東京都」 contains 「京都」, so a Kyoto check would misfire.
    if any(n in text for n in _PREF_REGION[0][1]):
        return "tokyo"
    for key, names in _PREF_REGION[1:]:
        if any(n in text for n in names):
            return key
    return None


def region_label(key: str | None, lang: str) -> str:
    for r in REGIONS:
        if r["key"] == key:
            return r["kr"] if lang == "kr" else r["en"]
    return "—"


_MONTHS_RE = re.compile(r"(?<![\d.])(\d+)\s*-?\s*(?:ヶ月|か月|カ月|ケ月|ヵ月|months?)", re.IGNORECASE)
_YEARS_RE = re.compile(r"(?<![\d.])(\d+)\s*-?\s*(?:年|years?)", re.IGNORECASE)
# 「1.5年」= 1 year 6 months; schools write 1 year 3/6/9 months as 「1.3年」「1.6年」「1.9年」.
_DECIMAL_YEARS_RE = re.compile(r"(?<![\d.])(\d+)\.(\d)\s*(?:年|years?)", re.IGNORECASE)
_DECIMAL_MONTHS = {"5": 6, "3": 3, "6": 6, "9": 9}


def course_months(course_name: str) -> int | None:
    """Course length in months parsed from names like 本科進学1年6ヶ月コース or 進学1.9年コース."""
    name = course_name or ""
    dec = _DECIMAL_YEARS_RE.search(name)
    if dec:
        extra = _DECIMAL_MONTHS.get(dec.group(2))
        if extra is None:
            return None
        return int(dec.group(1)) * 12 + extra
    years = _YEARS_RE.search(name)
    months = _MONTHS_RE.search(name)
    total = 0
    if years:
        total += int(years.group(1)) * 12
    if months:
        total += int(months.group(1))
    return total if 3 <= total <= 48 else None


def _int(value: Any) -> int | None:
    try:
        n = int(float(str(value).replace(",", "")))
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def _months_list(raw: Any) -> list[int]:
    out: list[int] = []
    for part in re.split(r"[,\s/、]+", str(raw or "")):
        n = _int(part)
        if n and 1 <= n <= 12 and n not in out:
            out.append(n)
    return out


def _has_dorm(meta: dict) -> bool:
    text = " ".join(str(x) for x in (meta.get("features") or [])).lower()
    return "dorm" in text or "寮" in text or "residence hall" in text


@lru_cache(maxsize=1)
def tuition_catalog() -> list[dict[str, Any]]:
    """Schools/universities with a usable fee, for the calculator and finder."""
    items: list[dict[str, Any]] = []
    for path in sorted(glob.glob(os.path.join(CONTENT_DIR, "school_*.md")) + glob.glob(os.path.join(CONTENT_DIR, "univ_*.md"))):
        if path.endswith("_kr.md"):
            continue
        try:
            meta = frontmatter.load(path).metadata
        except Exception:
            continue
        item_id = str(meta.get("id") or os.path.basename(path)[:-3])
        basic = meta.get("basic_info") or {}
        name = basic.get("name_display") or basic.get("name_en") or basic.get("name_ja") or item_id
        address = basic.get("address") or ""
        is_univ = item_id.startswith("univ_") or meta.get("category") == "university"
        entry: dict[str, Any] = {
            "id": item_id,
            "name": str(name),
            "name_ja": str(basic.get("name_ja") or ""),
            "type": "university" if is_univ else "school",
            "region": region_for_address(address),
            "dorm": _has_dorm(meta),
            "link": f"/school/{item_id}",
        }
        if is_univ:
            tuition = meta.get("tuition") or {}
            yearly = _int(tuition.get("yearly_tuition"))
            if not yearly:
                continue
            admission = _int(tuition.get("admission_fee")) or 0
            entry.update({
                "monthly_tuition": round(yearly / 12),
                "first_year": yearly + admission,
                "admission_fee": admission,
                "months": [4],
            })
        else:
            best_monthly = None
            months: list[int] = []
            for course in meta.get("courses") or []:
                if not isinstance(course, dict):
                    continue
                fees = _int(course.get("total_fees"))
                length = course_months(str(course.get("course_name") or ""))
                for m in _months_list(course.get("admission_month")):
                    if m not in months:
                        months.append(m)
                if fees and length:
                    monthly = fees / length
                    if best_monthly is None or monthly < best_monthly:
                        best_monthly = monthly
            if best_monthly is None:
                continue
            entry.update({
                "monthly_tuition": round(best_monthly),
                "first_year": round(best_monthly * 12),
                "admission_fee": 0,
                "months": sorted(months),
            })
        items.append(entry)
    return items


def calculator_payload(lang: str) -> dict[str, Any]:
    kr = lang == "kr"
    return {
        "regions": [{"key": r["key"], "label": r["kr"] if kr else r["en"], "rent": r["rent"], "food": r["food"]} for r in REGIONS],
        "fixed": [{"key": f["key"], "label": f["kr"] if kr else f["en"], "yen": f["yen"]} for f in FIXED_ITEMS],
        "food_styles": [{"key": f["key"], "label": f["kr"] if kr else f["en"], "factor": f["factor"]} for f in FOOD_STYLES],
        "schools": [
            {k: s[k] for k in ("id", "name", "type", "region", "monthly_tuition", "admission_fee")}
            for s in tuition_catalog()
        ],
    }


def finder_payload() -> list[dict[str, Any]]:
    return [
        {k: s[k] for k in ("id", "name", "name_ja", "type", "region", "dorm", "monthly_tuition", "first_year", "months", "link")}
        for s in tuition_catalog()
    ]


# ---------------------------------------------------------------- savings hub

SAVINGS_SECTIONS: list[dict[str, Any]] = [
    {"key": "groceries", "icon": "fa-basket-shopping", "en": "Groceries & food", "kr": "장보기·식비",
     "slugs": ["nichi-getsu-discount", "sunday-monday-discounts-japan", "supermarket-discounts", "gyomu-super-bulk-buy",
               "gyomu-super-budget-recipes", "cooking-at-home-vs-bento", "costco-japan-membership"]},
    {"key": "points", "icon": "fa-credit-card", "en": "Point cards & money", "kr": "포인트카드·돈 관리",
     "slugs": ["supermarket-point-cards", "supermarket-point-cards-comparison", "point-cards", "rakuten-ecosystem-guide",
               "budget-apps", "jp-bank-atm-fees", "remittance"]},
    {"key": "discounts", "icon": "fa-ticket", "en": "Student discounts & transport", "kr": "학생 할인·교통",
     "slugs": ["student-discounts", "train-pass", "transport-ic", "shinkansen-deals", "amazon-prime-student"]},
    {"key": "phone", "icon": "fa-mobile-screen", "en": "Phone, internet & gear", "kr": "휴대폰·인터넷·전자기기",
     "slugs": ["sim-card-guide", "soft-bank-air-vs-fiber", "second-hand-iphones-ios", "cheap-phone-accessories",
               "akihabara-pc-parts", "glasses-jins-zoff", "jins-zoff-prescription-glasses-guide"]},
    {"key": "home", "icon": "fa-couch", "en": "Home & everyday items", "kr": "살림·생활용품",
     "slugs": ["100-yen-stores", "daiso-kitchen-essentials", "thrift-stores-furniture", "mercari-guide-students",
               "drugstore-skincare-guide"]},
    {"key": "paperwork", "icon": "fa-file-signature", "en": "Paperwork that saves money", "kr": "돈 아끼는 행정 절차",
     "slugs": ["pension-exemption", "part-time-tax", "scholarship", "my-number-card"]},
]

SEASONAL_SLUGS: dict[int, list[str]] = {
    1: ["winter-room-heating", "seasonal-foods", "humidity-mold-prevention"],
    2: ["winter-room-heating", "seasonal-foods", "academic-calendar"],
    3: ["hanami-guide", "academic-calendar", "seasonal-foods"],
    4: ["hanami-guide", "golden-week", "seasonal-foods"],
    5: ["golden-week", "humidity-mold-prevention", "seasonal-foods"],
    6: ["humidity-mold-prevention", "seasonal-foods", "summer-festivals"],
    7: ["summer-festivals", "typhoon-prep", "seasonal-foods"],
    8: ["summer-festivals", "typhoon-prep", "seasonal-foods"],
    9: ["typhoon-prep", "school-festivals", "seasonal-foods"],
    10: ["school-festivals", "seasonal-foods", "winter-room-heating"],
    11: ["school-festivals", "winter-illumination", "winter-room-heating"],
    12: ["winter-illumination", "winter-room-heating", "seasonal-foods"],
}


def _guide_index(lang: str) -> dict[str, dict]:
    index: dict[str, dict] = {}
    for g in load_guides("en"):
        slug = g["link"].split("/guide/")[-1].split("?")[0]
        index[slug] = dict(g, link=f"/guide/{slug}?lang=en" if lang == "kr" else f"/guide/{slug}")
    if lang == "kr":
        for g in load_guides("kr"):
            slug = g["link"].split("/guide/")[-1].split("?")[0]
            index[slug] = dict(g, link=f"/guide/{slug}?lang=kr")
    return index


def savings_sections(lang: str) -> list[dict[str, Any]]:
    index = _guide_index(lang)
    out = []
    seen: set[str] = set()
    for section in SAVINGS_SECTIONS:
        guides = []
        for slug in section["slugs"]:
            if slug in index and slug not in seen:
                seen.add(slug)
                guides.append(index[slug])
        if guides:
            out.append({
                "key": section["key"],
                "icon": section["icon"],
                "title": section["kr"] if lang == "kr" else section["en"],
                "guides": guides,
            })
    return out


def seasonal_guides(lang: str, month: int) -> list[dict]:
    index = _guide_index(lang)
    return [index[s] for s in SEASONAL_SLUGS.get(month, []) if s in index]


def savings_slugs() -> frozenset[str]:
    return frozenset(s for sec in SAVINGS_SECTIONS for s in sec["slugs"])


COST_GUIDE_SLUGS = frozenset({"cost", "cost-seed", "housing", "housing-seed", "apartment-initial-costs", "scholarship"})


def tools_cta_kind(slug: str) -> str | None:
    """Which tool box a guide page should show below the article, if any."""
    if slug in COST_GUIDE_SLUGS:
        return "living_cost"
    if slug in savings_slugs():
        return "savings"
    return None
