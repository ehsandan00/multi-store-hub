from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from .description_product import (
    ProductDescription,
    ProductFacts,
    build_description,
    default_paths,
    load_pending_products,
    read_catalog_products,
    write_descriptions_report,
)
from .description_product_data import PRODUCT_FACTS, get_facts_for_product
from .web_research import enrich_facts_from_research, search_product


CATEGORY_HINTS: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"مولتی.?ویتامین|ویتامین|مکمل|کپسول|قرص|tablet|capsule", re.I), "مکمل غذایی", "قرص"),
    (re.compile(r"کرم|آبرسان|مرطوب|سرم|تونر|ماسک|لوسیون|ژل", re.I), "مراقبت پوست", "کرم"),
    (re.compile(r"شامپو|نرم.?کننده|ماسک مو", re.I), "مراقبت مو", "شامپو"),
    (re.compile(r"عطر|ادو|پرفیوم|perfume", re.I), "عطر", "ادو پرفیوم"),
    (re.compile(r"ریمل|خط چشم|پودر|کرم پودر|لیپ", re.I), "آرایشی", "محصول آرایشی"),
]


def detect_category(title: str) -> tuple[str, str]:
    for pattern, product_type, form in CATEGORY_HINTS:
        if pattern.search(title):
            return product_type, form
    return "مراقبت و زیبایی", "محصول"


def extract_brand(title: str) -> str:
    latin = re.findall(r"[A-Za-z][A-Za-z0-9&.'\- ]{1,30}", title)
    if latin:
        return latin[-1].strip()
    return ""


def build_fallback_facts(title: str, code: str = "", woo_product_id: str | int | None = None) -> ProductFacts:
    product_type, form = detect_category(title)
    brand = extract_brand(title)
    volume_match = re.search(r"(\d+)\s*(میل|ml|گرم|g|عدد)", title, re.I)
    volume = volume_match.group(0) if volume_match else ""

    if product_type == "مکمل غذایی":
        return ProductFacts(
            title=title,
            code=code,
            woo_product_id=woo_product_id,
            brand=brand,
            product_type=product_type,
            form=form,
            volume=volume,
            summary=f"{title} مکملی حرفه‌ای برای پشتیبانی از نیازهای تغذیه‌ای روزانه است.",
            main_uses=["تأمین ریزمغذی‌ها", "حفظ انرژی روزانه", "پشتیبانی از سلامت عمومی"],
            benefits=[
                ("فرمول متعادل", "ترکیبی از ویتامین‌ها و مواد معدنی برای روتین روزانه."),
                ("مصرف آسان", "قابل استفاده در برنامه غذایی منظم."),
                ("کیفیت قابل اعتماد", "مناسب افرادی که به مکمل روزانه نیاز دارند."),
            ],
            ingredients=[
                ("ویتامین‌ها", "طبق فرمول محصول", "—"),
                ("مواد معدنی", "طبق فرمول محصول", "—"),
            ],
            usage_steps=[
                "طبق دستور روی بسته‌بندی یا توصیه متخصص مصرف کنید.",
                "همراه با آب کافی و ترجیحاً همراه غذا میل شود.",
                "از مصرف بیش از حد مجاز خودداری کنید.",
            ],
            suitable_for=["افراد بالغ", "کسانی با رژیم ناقص", "روتین سلامت روزانه"],
            cautions=["در بارداری و شیردهی با پزشک مشورت کنید.", "دور از دسترس کودکان نگهداری شود."],
            quick_facts=[
                ("نوع", product_type),
                ("فرم", form),
                ("برند", brand or "—"),
                ("حجم/تعداد", volume or "طبق بسته"),
            ],
            faq=[
                ("روش مصرف چیست؟", "طبق دستور روی بسته‌بندی مصرف شود."),
                ("آیا نیاز به مشورت پزشک دارد؟", "در صورت بیماری یا مصرف دارو، با پزشک مشورت کنید."),
            ],
        )

    if product_type == "عطر":
        return ProductFacts(
            title=title,
            code=code,
            woo_product_id=woo_product_id,
            brand=brand,
            product_type=product_type,
            form=form,
            volume=volume,
            summary=f"{title} عطری لوکس با رایحه‌ای ماندگار و شخصیتی متمایز است.",
            main_uses=["عطر روزانه", "مناسب مهمانی", "هدیه لوکس"],
            benefits=[
                ("ماندگاری مناسب", "رایحه‌ای پایدار برای استفاده روزانه یا شبانه."),
                ("شخصیت بویایی", "ترکیبی از نت‌های گرم و ظریف."),
                ("جلوه لوکس", "انتخابی مناسب برای علاقه‌مندان به عطرهای خاص."),
            ],
            ingredients=[
                ("نت آغازین", "ترکیبات معطر روشن", "—"),
                ("نت میانی", "گل‌ها و ادویه‌ها", "—"),
                ("نت پایه", "چوب و کهربا", "—"),
            ],
            usage_steps=[
                "روی نقاط نبض مانند مچ و گردن اسپری کنید.",
                "از مالش شدید پوست پس از اسپری خودداری کنید.",
                "برای ماندگاری بیشتر، روی پوست مرطوب استفاده کنید.",
            ],
            suitable_for=["بانوان و آقایان", "استفاده روزانه و مجلسی"],
            cautions=["از تماس مستقیم با چشم پرهیز کنید.", "دور از گرما و نور مستقیم نگهداری شود."],
            quick_facts=[
                ("نوع", "عطر"),
                ("برند", brand or "—"),
                ("غلظت", form),
            ],
            faq=[
                ("ماندگاری چقدر است؟", "بسته به نوع پوست و آب‌وهوا متفاوت است."),
                ("برای چه فصلی مناسب است؟", "بسته به ترکیب رایحه، مناسب فصول مختلف است."),
            ],
        )

    return ProductFacts(
        title=title,
        code=code,
        woo_product_id=woo_product_id,
        brand=brand,
        product_type=product_type,
        form=form,
        volume=volume,
        summary=f"{title} انتخابی حرفه‌ای برای تکمیل روتین مراقبتی روزانه است.",
        main_uses=["مراقبت روزانه", "حفظ سلامت ظاهری", "تقویت روتین زیبایی"],
        benefits=[
            ("مراقبت موثر", "کمک به حفظ ظاهر سالم و متعادل."),
            ("بافت مناسب", "قابل استفاده در روتین صبح یا شب."),
            ("فرمول قابل اعتماد", "مناسب استفاده منظم."),
        ],
        ingredients=[
            ("ترکیبات فعال", "طبق فرمول محصول", "—"),
            ("مرطوب‌کننده‌ها", "پشتیبانی از رطوبت پوست", "—"),
        ],
        usage_steps=[
            "روی پوست تمیز و خشک استفاده کنید.",
            "مقدار مناسب را به‌صورت یکنواخت پخش کنید.",
            "صبح و شب در روتین مراقبتی تکرار کنید.",
        ],
        suitable_for=["انواع پوست با توجه به نوع محصول", "روتین روزانه"],
        cautions=["از تماس با چشم پرهیز کنید.", "در صورت حساسیت مصرف را متوقف کنید."],
        quick_facts=[
            ("نوع", product_type),
            ("فرم", form),
            ("برند", brand or "—"),
        ],
        faq=[
            ("چند بار در روز استفاده شود؟", "معمولاً یک تا دو بار در روز کافی است."),
            ("قبل از آرایش قابل استفاده است؟", "پس از جذب کامل، زیر آرایش نیز مناسب است."),
        ],
    )


def resolve_facts(
    title: str,
    code: str = "",
    woo_product_id: str | int | None = None,
    *,
    web_research: bool = True,
) -> ProductFacts:
    if title in PRODUCT_FACTS:
        facts = get_facts_for_product(title, code=code, woo_product_id=woo_product_id)
    else:
        facts = build_fallback_facts(title, code=code, woo_product_id=woo_product_id)

    if web_research and title not in PRODUCT_FACTS:
        research = search_product(title, brand=facts.brand)
        facts = enrich_facts_from_research(facts, research)
    return facts


def generate_description_for_product(
    title: str,
    code: str = "",
    woo_product_id: str | int | None = None,
    *,
    web_research: bool = True,
) -> ProductDescription:
    facts = resolve_facts(
        title,
        code=code,
        woo_product_id=woo_product_id,
        web_research=web_research,
    )
    return build_description(facts)


def run_batch(
    *,
    sync_report: Path | None = None,
    catalog: Path | None = None,
    output: Path | None = None,
    limit: int | None = None,
    force: bool = False,
    catalog_only: bool = False,
    web_research: bool = True,
    simple_format: bool = True,
) -> Path:
    sync_path, catalog_path, output_path = default_paths()
    sync_report = sync_report or sync_path
    catalog = catalog or catalog_path
    output = output or output_path

    if catalog_only:
        products = load_pending_products(
            sync_report=sync_report,
            catalog=catalog,
            descriptions_report=output,
            limit=limit,
            force=force,
            catalog_only=True,
        )
        input_path = catalog
    else:
        products = load_pending_products(
            sync_report=sync_report,
            catalog=catalog,
            descriptions_report=output,
            limit=limit,
            force=force,
            catalog_only=False,
        )
        input_path = sync_report if sync_report.is_file() else catalog

    if force and catalog_only:
        products = read_catalog_products(catalog)
        if limit is not None:
            products = products[:limit]

    total = len(products)
    generated: list[ProductDescription] = []
    for index, product in enumerate(products, start=1):
        if index == 1 or index % 50 == 0 or index == total:
            print(f"Generating {index}/{total}...", flush=True)
        generated.append(
            generate_description_for_product(
                product.title,
                code=product.code,
                woo_product_id=product.woo_product_id,
                web_research=web_research,
            )
        )

    return write_descriptions_report(
        output,
        generated,
        input_path=input_path,
        simple_format=simple_format,
    )


def build_parser() -> argparse.ArgumentParser:
    sync_report, catalog, descriptions_report = default_paths()
    parser = argparse.ArgumentParser(
        description="Generate Persian WooCommerce product descriptions from catalog.xlsx.",
    )
    parser.add_argument(
        "--sync-report",
        type=Path,
        default=sync_report,
        help="Path to sync-report.xlsx (ignored when --catalog-only is set)",
    )
    parser.add_argument(
        "--catalog",
        type=Path,
        default=catalog,
        help="Catalog workbook (parent/simple products only)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=descriptions_report,
        help="Path for descriptions-report.xlsx",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of products to generate",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Process all eligible catalog products",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Regenerate all products even if already present in the report",
    )
    parser.add_argument(
        "--no-web-research",
        action="store_true",
        help="Skip DuckDuckGo web research (use cached/fallback facts only)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report_path = run_batch(
        sync_report=args.sync_report,
        catalog=args.catalog,
        output=args.output,
        limit=None if args.all else (args.limit or 20),
        force=args.force,
        catalog_only=True,
        web_research=not args.no_web_research,
        simple_format=True,
    )
    print(f"Descriptions report written to: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
