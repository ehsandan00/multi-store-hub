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
    merge_descriptions,
    read_catalog_products,
    read_descriptions_report,
    write_descriptions_report,
)
from .description_product_data import PRODUCT_FACTS, get_facts_for_product
from .web_research import enrich_facts_from_research, load_cache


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
                (f"روش مصرف {title} چیست؟", "طبق دستور روی بسته‌بندی مصرف شود."),
                (f"آیا {title} نیاز به مشورت پزشک دارد؟", "در صورت بیماری یا مصرف دارو، با پزشک مشورت کنید."),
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
                (f"ماندگاری {title} چقدر است؟", "بسته به نوع پوست و آب‌وهوا متفاوت است."),
                (f"{title} برای چه فصلی مناسب است؟", "بسته به ترکیب رایحه، مناسب فصول مختلف است."),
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
            (f"{title} چند بار در روز استفاده شود؟", "معمولاً یک تا دو بار در روز کافی است."),
            (f"آیا {title} قبل از آرایش قابل استفاده است؟", "پس از جذب کامل، زیر آرایش نیز مناسب است."),
        ],
    )


def resolve_facts(
    title: str,
    code: str = "",
    woo_product_id: str | int | None = None,
    *,
    use_web_research: bool = False,
    research_cache: dict[str, dict] | None = None,
) -> ProductFacts:
    if title in PRODUCT_FACTS:
        facts = get_facts_for_product(title, code=code, woo_product_id=woo_product_id)
    else:
        facts = build_fallback_facts(title, code=code, woo_product_id=woo_product_id)

    if use_web_research and title not in PRODUCT_FACTS:
        facts = enrich_facts_from_research(
            facts,
            cache=research_cache,
            use_web=True,
        )
    return facts


def generate_description_for_product(
    title: str,
    code: str = "",
    woo_product_id: str | int | None = None,
    *,
    use_web_research: bool = False,
    research_cache: dict[str, dict] | None = None,
) -> ProductDescription:
    facts = resolve_facts(
        title,
        code=code,
        woo_product_id=woo_product_id,
        use_web_research=use_web_research,
        research_cache=research_cache,
    )
    return build_description(facts)


def run_batch(
    *,
    sync_report: Path | None = None,
    catalog: Path | None = None,
    output: Path | None = None,
    limit: int | None = None,
    all_products: bool = False,
    force: bool = False,
    use_web_research: bool = False,
) -> Path:
    sync_path, catalog_path, output_path = default_paths()
    sync_report = sync_report or sync_path
    catalog = catalog or catalog_path
    output = output or output_path

    if all_products:
        products = read_catalog_products(catalog)
        input_path = catalog
    else:
        products = load_pending_products(
            sync_report=sync_report,
            catalog=catalog,
            descriptions_report=output,
            limit=limit,
            all_products=False,
            force=force,
        )
        input_path = catalog if catalog.is_file() else sync_report

    if limit is not None and not all_products:
        products = products[:limit]

    research_cache = load_cache() if use_web_research else {}
    generated = [
        generate_description_for_product(
            product.title,
            code=product.code,
            woo_product_id=product.woo_product_id,
            use_web_research=use_web_research,
            research_cache=research_cache,
        )
        for product in products
    ]

    if force:
        merged = generated
    else:
        existing = read_descriptions_report(output) if output.is_file() else {}
        merged = merge_descriptions(existing, generated)

    return write_descriptions_report(
        output,
        merged,
        input_path=input_path,
        simple=True,
    )


def build_parser() -> argparse.ArgumentParser:
    sync_report, catalog, descriptions_report = default_paths()
    parser = argparse.ArgumentParser(
        description="Generate Persian WooCommerce product descriptions from catalog or sync report.",
    )
    parser.add_argument(
        "--sync-report",
        type=Path,
        default=sync_report,
        help="Path to sync-report.xlsx (Results sheet)",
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
        help="Maximum number of products to generate (default: all pending)",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Process all eligible catalog products",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Regenerate even if product already exists in output",
    )
    parser.add_argument(
        "--web-research",
        action="store_true",
        help="Search the web to enrich products without researched facts (cached)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report_path = run_batch(
        sync_report=args.sync_report,
        catalog=args.catalog,
        output=args.output,
        limit=args.limit,
        all_products=args.all,
        force=args.force,
        use_web_research=args.web_research,
    )
    from openpyxl import load_workbook

    workbook = load_workbook(report_path, read_only=True, data_only=True)
    sheet = workbook.worksheets[0]
    row_count = sheet.max_row - 1
    workbook.close()
    print(f"Descriptions report written to: {report_path}")
    print(f"Total products: {row_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
