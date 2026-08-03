from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

import requests

from .description_product import ProductFacts

DEFAULT_CACHE_PATH = Path(__file__).resolve().parents[2] / "data" / "web-research-cache.json"
SEARCH_DELAY_SECONDS = 0.4


def default_cache_path() -> Path:
    return DEFAULT_CACHE_PATH


def load_cache(path: Path | None = None) -> dict[str, Any]:
    cache_path = path or default_cache_path()
    if not cache_path.is_file():
        return {}
    return json.loads(cache_path.read_text(encoding="utf-8"))


def save_cache(cache: dict[str, Any], path: Path | None = None) -> None:
    cache_path = path or default_cache_path()
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(cache, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _cache_key(title: str, brand: str = "") -> str:
    return re.sub(r"\s+", " ", f"{title} {brand}".strip())


def search_product(
    title: str,
    *,
    brand: str = "",
    cache_path: Path | None = None,
    use_cache: bool = True,
) -> dict[str, Any]:
    key = _cache_key(title, brand)
    cache = load_cache(cache_path) if use_cache else {}
    if use_cache and key in cache:
        return cache[key]

    query = f"{title} {brand} product ingredients usage benefits".strip()
    result: dict[str, Any] = {"query": query, "snippets": [], "found": False}
    try:
        response = requests.get(
            "https://html.duckduckgo.com/html/",
            params={"q": query},
            timeout=20,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                )
            },
        )
        response.raise_for_status()
        snippets = re.findall(
            r'class="result__snippet"[^>]*>(.*?)</(?:a|td|div)>',
            response.text,
            flags=re.I | re.S,
        )
        cleaned: list[str] = []
        for snippet in snippets[:6]:
            text = re.sub(r"<[^>]+>", " ", snippet)
            text = re.sub(r"\s+", " ", text).strip()
            if text and len(text) > 20:
                cleaned.append(text)
        result["snippets"] = cleaned
        result["found"] = bool(cleaned)
    except Exception as exc:
        result["error"] = str(exc)

    if use_cache:
        cache[key] = result
        save_cache(cache, cache_path)
    time.sleep(SEARCH_DELAY_SECONDS)
    return result


def enrich_facts_from_research(
    facts: ProductFacts,
    research: dict[str, Any],
) -> ProductFacts:
    snippets = research.get("snippets") or []
    if not snippets:
        return facts

    combined = " ".join(snippets[:2])
    summary = facts.summary
    if not summary or len(summary) < 40:
        summary = (
            f"{facts.title} "
            f"{combined[:280].rstrip()}…"
            if len(combined) > 280
            else f"{facts.title} {combined}"
        )

    faq = list(facts.faq)
    product_name = facts.title
    auth_question = f"آیا {product_name} اصل است؟"
    if not any(auth_question in q for q, _ in faq):
        faq.append(
            (
                auth_question,
                "برای اطمینان از اصالت، از فروشگاه‌های معتبر با ضمانت اصالت کالا خرید کنید.",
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
        benefits=list(facts.benefits),
        ingredients=list(facts.ingredients),
        usage_steps=list(facts.usage_steps),
        suitable_for=list(facts.suitable_for),
        cautions=list(facts.cautions),
        quick_facts=list(facts.quick_facts),
        faq=faq,
        summary=summary,
        category_hint=facts.category_hint,
    )
