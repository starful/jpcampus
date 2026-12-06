"""Student-life tools: living-cost calculator, school finder, savings hub."""
from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.student_tools import (
    course_months,
    region_for_address,
    savings_sections,
    tools_cta_kind,
    tuition_catalog,
)

client = TestClient(app)


@pytest.mark.parametrize(
    "name, months",
    [
        ("本科進学1年6ヶ月コース", 18),
        ("本科一般6ヶ月コース", 6),
        ("一般2年コース", 24),
        ("進学1.3年コース", 15),
        ("進学1.5年コース", 18),
        ("進学1.6年コース", 18),
        ("進学1.9年コース", 21),
        ("2-year course", 24),
        ("進学コース", None),
        ("進学1.2年コース", None),
    ],
)
def test_course_months(name, months):
    assert course_months(name) == months


@pytest.mark.parametrize(
    "address, region",
    [
        ("東京都新宿区高田馬場1-1", "tokyo"),
        ("160 Yaraicho, Shinjuku-ku, Tokyo", "tokyo"),
        ("京都府京都市左京区", "kinki"),
        ("静岡県富士宮市大宮町10-9", "chubu"),
        ("Higashi-ku, Fukuoka", "kyushu"),
        ("5-11-1 Iida, Kofu, Yamanashi", "kanto"),
        ("", None),
    ],
)
def test_region_for_address(address, region):
    assert region_for_address(address) == region


def test_tuition_catalog_has_plausible_fees():
    items = tuition_catalog()
    schools = [i for i in items if i["type"] == "school"]
    assert len(schools) > 100
    # A language school under ¥30,000/month means a course length was misparsed.
    assert min(i["monthly_tuition"] for i in schools) >= 30000
    assert all(i["region"] for i in items)


@pytest.mark.parametrize("path", ["/tools/living-cost", "/tools/school-finder", "/savings"])
@pytest.mark.parametrize("lang", ["en", "kr"])
def test_tool_pages_render_indexable(path, lang):
    url = path + ("?lang=kr" if lang == "kr" else "")
    res = client.get(url)
    assert res.status_code == 200
    canonical = re.search(r'rel="canonical" href="([^"]+)"', res.text).group(1)
    assert canonical == "https://jpcampus.net" + url
    assert 'content="index,follow"' in res.text
    assert re.search(r'<meta name="description" content="[^"]{60,}"', res.text)


def test_tool_pages_in_sitemap():
    xml = client.get("/sitemap.xml").text
    for path in ("/tools/living-cost", "/tools/school-finder", "/savings"):
        assert f"https://jpcampus.net{path}<" in xml
        assert f"https://jpcampus.net{path}?lang=kr<" in xml


def test_savings_hub_links_existing_guides():
    sections = savings_sections("en")
    assert len(sections) >= 5
    for section in sections:
        for guide in section["guides"]:
            assert client.get(guide["link"]).status_code == 200


def test_guide_tool_boxes():
    assert tools_cta_kind("cost") == "living_cost"
    assert tools_cta_kind("nichi-getsu-discount") == "savings"
    assert tools_cta_kind("karaoke-guide") is None
    html = client.get("/guide/cost").text
    assert 'href="/tools/living-cost?lang=en"' in html
