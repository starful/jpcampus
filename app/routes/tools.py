"""Student-life tools: living-cost calculator, school finder, savings hub."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse

from app.deps import templates
from app.seo import build_meta_description, build_meta_title, seo_url_context
from app.student_tools import (
    FIXED_ITEMS,
    FOOD_STYLES,
    JASSO_SOURCE,
    REGIONS,
    calculator_payload,
    finder_payload,
    savings_sections,
    seasonal_guides,
    tuition_catalog,
)
from app.utils import get_ui_text

router = APIRouter()

JST = timezone(timedelta(hours=9))


def _lang(lang: str) -> str:
    return "kr" if lang in ("kr", "ko") else "en"


def _json(data) -> str:
    # Safe inside <script type="application/json">.
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def _faq_json_ld(rows: list[tuple[str, str]]) -> str:
    return json.dumps({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in rows
        ],
    }, ensure_ascii=False)


def _living_cost_faq(lang: str) -> list[tuple[str, str]]:
    tokyo = next(r for r in REGIONS if r["key"] == "tokyo")
    kyushu = next(r for r in REGIONS if r["key"] == "kyushu")
    fixed = sum(f["yen"] for f in FIXED_ITEMS)
    tokyo_living = tokyo["rent"] + tokyo["food"] + fixed
    kyushu_living = kyushu["rent"] + kyushu["food"] + fixed
    if lang == "kr":
        return [
            ("도쿄 유학생 한 달 생활비는 얼마인가요?",
             f"JASSO 2023년 조사 평균으로 도쿄는 월세 약 {tokyo['rent']:,}엔, 식비 약 {tokyo['food']:,}엔이에요. "
             f"광열비·교통비·보험·여가·기타를 더하면 학비를 빼고 월 약 {tokyo_living:,}엔이 기준이에요."),
            ("지방에서 유학하면 얼마나 아낄 수 있나요?",
             f"규슈 평균 월세는 약 {kyushu['rent']:,}엔으로 도쿄보다 {tokyo['rent'] - kyushu['rent']:,}엔 낮아요. "
             f"같은 기준으로 학비 제외 월 약 {kyushu_living:,}엔이에요."),
            ("이 계산기의 숫자는 어디서 나왔나요?",
             "지역별 월세·식비와 항목별 평균은 일본학생지원기구(JASSO) 사비 외국인 유학생 생활실태조사(2023년도)를 썼어요. "
             "학비는 JP Campus 학교 페이지의 코스 학비예요. 식비 스타일 보정은 대략적인 추정이에요."),
        ]
    return [
        ("How much does an international student spend per month in Tokyo?",
         f"In JASSO's 2023 survey, Tokyo students averaged about ¥{tokyo['rent']:,} on rent and ¥{tokyo['food']:,} on food. "
         f"Adding utilities, commute, insurance, hobbies and other daily costs gives roughly ¥{tokyo_living:,} a month before tuition."),
        ("How much cheaper is studying outside Tokyo?",
         f"Average rent in Kyushu is about ¥{kyushu['rent']:,}, ¥{tokyo['rent'] - kyushu['rent']:,} less than Tokyo. "
         f"On the same basis that is about ¥{kyushu_living:,} a month before tuition."),
        ("Where do the numbers in this calculator come from?",
         "Regional rent and food plus the other monthly items come from JASSO's 2023 survey of privately financed international students. "
         "Tuition comes from course fees on JP Campus school pages. The food-style adjustment is a rough estimate."),
    ]


@router.get("/tools/living-cost", response_class=HTMLResponse)
async def living_cost(request: Request, lang: str = Query("en")):
    lk = _lang(lang)
    ui = get_ui_text(lang)
    fixed_total = sum(f["yen"] for f in FIXED_ITEMS)
    region_rows = [
        {
            "label": r["kr"] if lk == "kr" else r["en"],
            "rent": r["rent"],
            "food": r["food"],
            "living": r["rent"] + r["food"] + fixed_total,
        }
        for r in REGIONS
    ]
    faq = _living_cost_faq(lk)
    title = (
        "일본 유학생 생활비 계산기 — 지역별 월세·식비"
        if lk == "kr" else
        "Japan Student Living Cost Calculator by City"
    )
    desc = (
        "도쿄·오사카·후쿠오카 등 지역과 식비 스타일, 학교를 고르면 일본 유학 월 생활비와 학비가 나와요. JASSO 2023 조사 기준."
        if lk == "kr" else
        "Estimate your monthly cost of living in Japan as a student: pick a city, rent, food style and school. Based on JASSO 2023 survey data."
    )
    return templates.TemplateResponse(request, "tools_living_cost.html", {
        "current_lang": lang,
        "lk": lk,
        "ui": ui,
        **seo_url_context("/tools/living-cost", lang),
        "meta_title": build_meta_title(title, lang),
        "meta_description": build_meta_description(desc, desc),
        "page_title": title,
        "payload_json": _json(calculator_payload(lk)),
        "region_rows": region_rows,
        "fixed_items": [{"label": f["kr"] if lk == "kr" else f["en"], "yen": f["yen"]} for f in FIXED_ITEMS],
        "food_styles": [{"label": f["kr"] if lk == "kr" else f["en"], "factor": f["factor"]} for f in FOOD_STYLES],
        "school_count": len(tuition_catalog()),
        "source": JASSO_SOURCE,
        "faq": faq,
        "faq_json_ld": _faq_json_ld(faq),
    })


@router.get("/tools/school-finder", response_class=HTMLResponse)
async def school_finder(request: Request, lang: str = Query("en")):
    lk = _lang(lang)
    ui = get_ui_text(lang)
    items = finder_payload()
    schools = sum(1 for i in items if i["type"] == "school")
    title = (
        "일본 어학교·대학 찾기 — 입학월·학비·지역·기숙사"
        if lk == "kr" else
        "Find a School in Japan by Intake, Budget & Dorm"
    )
    desc = (
        f"일본어학교 {schools}곳과 대학을 입학월, 월 학비, 지역, 기숙사 여부로 걸러 보세요. 학비는 각 학교 코스 기준."
        if lk == "kr" else
        f"Filter {schools} Japanese language schools and universities by intake month, monthly tuition, region and dormitory. Fees from each school's courses."
    )
    regions = [{"key": r["key"], "label": r["kr"] if lk == "kr" else r["en"]} for r in REGIONS]
    region_names = {r["key"]: r["label"] for r in regions}
    initial = sorted((i for i in items if i["type"] == "school"), key=lambda i: i["monthly_tuition"])[:30]
    return templates.TemplateResponse(request, "tools_school_finder.html", {
        "initial_items": [dict(i, region_label=region_names.get(i["region"], "—")) for i in initial],
        "current_lang": lang,
        "lk": lk,
        "ui": ui,
        **seo_url_context("/tools/school-finder", lang),
        "meta_title": build_meta_title(title, lang),
        "meta_description": build_meta_description(desc, desc),
        "page_title": title,
        "items_json": _json(items),
        "regions": regions,
        "total_items": len(items),
        "total_schools": schools,
        "total_universities": len(items) - schools,
    })


@router.get("/savings", response_class=HTMLResponse)
async def savings_hub(request: Request, lang: str = Query("en")):
    lk = _lang(lang)
    ui = get_ui_text(lang)
    now = datetime.now(JST)
    sections = savings_sections(lk)
    title = (
        "일본 유학생 절약 가이드 모음 — 장보기·할인·포인트"
        if lk == "kr" else
        "Save Money in Japan: Student Budget Guides"
    )
    desc = (
        "일본 마트 요일 할인, 포인트카드, 학생 할인, 통학 정기권, 저렴한 SIM까지 유학생 생활비를 줄이는 가이드를 한곳에 모았어요."
        if lk == "kr" else
        "Every JP Campus money-saving guide in one place: supermarket sale days, point cards, student discounts, commuter passes, cheap SIMs and more."
    )
    return templates.TemplateResponse(request, "savings.html", {
        "current_lang": lang,
        "lk": lk,
        "ui": ui,
        **seo_url_context("/savings", lang),
        "meta_title": build_meta_title(title, lang),
        "meta_description": build_meta_description(desc, desc),
        "page_title": title,
        "sections": sections,
        "guide_total": sum(len(s["guides"]) for s in sections),
        "seasonal": seasonal_guides(lk, now.month),
        "month_label": (f"{now.month}월" if lk == "kr" else now.strftime("%B")),
    })
