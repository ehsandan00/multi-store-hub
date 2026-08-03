from __future__ import annotations

import json
import re
import time
from html import unescape
from pathlib import Path
from urllib.parse import quote_plus

import requests

from .description_product import ProductFacts

DEFAULT_CACHE_PATH = Path(__file__).resolve().parents[2] / "data" / "web-research-cache.json"
SEARCH_DELAY_SECONDS = 0.35


def _default_cache_path() -> Path:
    return DEFAULT_CACHE_PATH


def load_cache(path: Path | None = None) -> dict[str, dict]:
    cache_path = path or _default_cache_path()
    if not cache_path.is_file():
        return {}
    try:
        return json.loads(cache_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def save_cache(cache: dict[str, dict], path: Path | None = None) -> None:
    cache_path = path or _default_cache_path()
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(cache, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _clean_snippet(text: str) -> str:
    cleaned = unescape(re.sub(r"<[^>]+>", " ", text))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:500]


def search_product_snippets(title: str, brand: str = "") -> list[str]:
    query = f"{title} {brand}".strip()
    url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; WooDescriptionBot/1.0)",
    }
    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
    except requests.RequestException:
        return []
    snippets: list[str] = []
    for match in re.finditer(
        r"class=\"result__snippet\"[^>]*>(.*?)</(?:a|span|div)>",
        response.text,
        flags=re.I | re.S,
    ):
        snippet = _clean_snippet(match.group(1))
        if snippet and len(snippet) > 30:
            snippets.append(snippet)
        if len(snippets) >= 4:
            break
    return snippets


def enrich_facts_from_research(
    facts: ProductFacts,
    *,
    cache: dict[str, dict] | None = None,
    cache_path: Path | None = None,
    use_web: bool = True,
) -> ProductFacts:
    if facts.summary and facts.benefits and facts.faq:
        return facts

    working_cache = cache if cache is not None else load_cache(cache_path)
    entry = working_cache.get(facts.title, {})
    snippets = entry.get("snippets", [])

    if use_web and not snippets:
        snippets = search_product_snippets(facts.title, facts.brand)
        if snippets:
            working_cache[facts.title] = {
                "snippets": snippets,
                "brand": facts.brand,
                "code": facts.code,
            }
            save_cache(working_cache, cache_path)
            time.sleep(SEARCH_DELAY_SECONDS)

    if not snippets:
        return facts

    summary = facts.summary or snippets[0]
    benefits = list(facts.benefits)
    if not benefits and len(snippets) > 1:
        benefits.append(("مزیت کلیدی", snippets[1][:180]))

    faq = list(facts.faq)
    if not faq:
        faq.append(
            (
                f"{facts.title} برای چه کسانی مناسب است؟",
                snippets[0][:220] if snippets else "طبق نوع پوست و نیاز شخصی انتخاب شود.",
            )
        )

    return ProductFacts(
        title=facts.title,
        woo_product_id=facts.woo_product_id,
        code=facts.code,
        brand=facts.brand,
        product_type=facts.product_type,
        form=facts.form,
        volume=facts.volume,
        count=facts.count,
        main_uses=list(facts.main_uses),
        benefits=benefits,
        ingredients=list(facts.ingredients),
        usage_steps=list(facts.usage_steps),
        suitable_for=list(facts.suitable_for),
        cautions=list(facts.cautions),
        quick_facts=list(facts.quick_facts),
        faq=faq,
        summary=summary,
        category_hint=facts.category_hint,
    )
