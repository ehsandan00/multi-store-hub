from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

DESCRIPTION_HEADERS = [
    "woo_product_id",
    "code",
    "title",
    "short_description",
    "description",
    "infographic",
    "table_html",
    "faq_html",
    "seo_title",
    "status",
    "notes",
]

SIMPLE_REPORT_HEADERS = [
    "sku",
    "product_name",
    "short_description",
    "full_description",
]

SYNC_RESULT_HEADERS = {
    "woo_product_id",
    "title",
    "code",
    "excel_row",
    "product_type",
    "action",
}


@dataclass
class ProductFacts:
    title: str
    woo_product_id: str | int | None = None
    code: str = ""
    brand: str = ""
    product_type: str = ""
    form: str = ""
    volume: str = ""
    count: str = ""
    main_uses: list[str] = field(default_factory=list)
    benefits: list[tuple[str, str]] = field(default_factory=list)
    ingredients: list[tuple[str, str, str]] = field(default_factory=list)
    usage_steps: list[str] = field(default_factory=list)
    suitable_for: list[str] = field(default_factory=list)
    cautions: list[str] = field(default_factory=list)
    quick_facts: list[tuple[str, str]] = field(default_factory=list)
    faq: list[tuple[str, str]] = field(default_factory=list)
    summary: str = ""
    category_hint: str = ""


@dataclass
class ProductDescription:
    woo_product_id: str | int | None
    code: str
    title: str
    short_description: str
    description: str
    infographic: str
    table_html: str
    faq_html: str
    seo_title: str
    status: str = "generated"
    notes: str = ""
    full_description: str = ""

    def ensure_full_description(self) -> str:
        if self.full_description:
            return self.full_description
        return build_full_description(self.description, self.table_html, self.faq_html)


def _slug_words(title: str) -> str:
    cleaned = re.sub(r"\s+", " ", title.strip())
    return cleaned


def generate_seo_title(facts: ProductFacts) -> str:
    parts = [facts.title]
    if facts.brand and facts.brand not in facts.title:
        parts.append(facts.brand)
    if facts.form:
        parts.append(facts.form)
    if facts.volume:
        parts.append(facts.volume)
    return " | ".join(dict.fromkeys(part for part in parts if part))


def generate_short_description(facts: ProductFacts) -> str:
    summary = facts.summary or (
        f"{facts.title} یک انتخاب حرفه‌ای برای مراقبت روزانه است "
        f"و به حفظ ظاهر سالم و متعادل کمک می‌کند."
    )
    uses = facts.main_uses[:3] or ["مراقبت روزانه", "تقویت روتین زیبایی", "حفظ سلامت ظاهری"]
    use_text = "، ".join(uses)
    tips = facts.usage_steps[:2] or [
        "قبل از استفاده، پوست را تمیز و خشک کنید.",
        "محصول را به‌صورت یکنواخت و با مقدار مناسب استفاده کنید.",
    ]
    return (
        f"<p>{summary}</p>"
        f"<p>این محصول برای {use_text} مناسب است. "
        f"{tips[0]} "
        f"{'همچنین ' + tips[1] if len(tips) > 1 else ''}"
        f"در صورت حساسیت پوستی، ابتدا تست پچ انجام دهید.</p>"
    )


def build_infographic_html(facts: ProductFacts) -> str:
    pills = facts.main_uses[:4] or [item[0] for item in facts.benefits[:4]]
    pill_html = "".join(
        f'<span class="info-pill">{_escape_html(item)}</span>' for item in pills if item
    )
    benefit_cards = ""
    for emoji, (title, body) in zip(
        ["✨", "💗", "🌸", "🧴", "💎", "🧬"],
        facts.benefits[:6],
    ):
        benefit_cards += (
            f'<article class="benefit-card">'
            f'<span class="benefit-icon">{emoji}</span>'
            f"<h4>{_escape_html(title)}</h4>"
            f"<p>{_escape_html(body)}</p>"
            f"</article>"
        )
    ingredient_cards = ""
    for name, role, note in facts.ingredients[:6]:
        ingredient_cards += (
            f'<article class="ingredient-card">'
            f"<h4>{_escape_html(name)}</h4>"
            f'<span class="ingredient-role">{_escape_html(role)}</span>'
            f"<p>{_escape_html(note)}</p>"
            f"</article>"
        )
    usage_cards = ""
    for index, step in enumerate(facts.usage_steps[:4], start=1):
        usage_cards += (
            f'<article class="usage-step">'
            f'<span class="step-num">{index}</span>'
            f"<p>{_escape_html(step)}</p>"
            f"</article>"
        )
    quick_facts = ""
    for label, value in facts.quick_facts[:6]:
        quick_facts += (
            f'<div class="fact-item"><span class="fact-label">{_escape_html(label)}</span>'
            f'<strong class="fact-value">{_escape_html(value)}</strong></div>'
        )
    suitable = "".join(f"<li>{_escape_html(item)}</li>" for item in facts.suitable_for[:5])
    cautions = "".join(f"<li>{_escape_html(item)}</li>" for item in facts.cautions[:5])
    takeaway = facts.summary or f"{facts.title} گزینه‌ای مطمئن برای تکمیل روتین مراقبتی شماست."

    return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<style>
.lux-beauty-infographic,
.lux-beauty-infographic *,
.lux-beauty-infographic *::before,
.lux-beauty-infographic *::after {{
  box-sizing: border-box;
}}
.lux-beauty-infographic {{
  width: 100%;
  max-width: 750px;
  margin: 0 auto;
  color: #5C4E55;
  font-family: inherit;
  line-height: 1.8;
}}
.lux-beauty-infographic .hero {{
  background: linear-gradient(145deg, #FFFFFF 0%, #F7F0F3 55%, #FFF9FB 100%);
  border: 1px solid #D9C6CC;
  border-radius: 28px;
  padding: clamp(18px, 4vw, 28px);
  box-shadow: 0 10px 28px rgba(166, 130, 151, 0.12);
  margin-bottom: 18px;
}}
.lux-beauty-infographic .hero h2 {{
  margin: 0 0 10px;
  color: #8C6A7C;
  font-size: clamp(18px, 4.5vw, 22px);
  line-height: 1.5;
}}
.lux-beauty-infographic .hero p {{
  margin: 0 0 14px;
  color: #7A6F75;
  font-size: clamp(14px, 3.6vw, 15px);
}}
.lux-beauty-infographic .pill-row {{
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}}
.lux-beauty-infographic .info-pill {{
  display: inline-flex;
  align-items: center;
  padding: 6px 12px;
  border-radius: 999px;
  background: #D1B3C4;
  color: #5C4E55;
  font-size: 13px;
}}
.lux-beauty-infographic .section {{
  margin-bottom: 16px;
}}
.lux-beauty-infographic .section h3 {{
  margin: 0 0 12px;
  color: #A68297;
  font-size: clamp(16px, 4vw, 19px);
}}
.lux-beauty-infographic .facts-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 10px;
}}
.lux-beauty-infographic .fact-item {{
  background: #FFFFFF;
  border: 1px solid #D9C6CC;
  border-radius: 16px;
  padding: 12px;
}}
.lux-beauty-infographic .fact-label {{
  display: block;
  color: #7A6F75;
  font-size: 13px;
  margin-bottom: 4px;
}}
.lux-beauty-infographic .fact-value {{
  color: #5C4E55;
  font-size: 14px;
}}
.lux-beauty-infographic .benefit-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 12px;
}}
.lux-beauty-infographic .benefit-card,
.lux-beauty-infographic .ingredient-card,
.lux-beauty-infographic .usage-step {{
  background: #F7F0F3;
  border: 1px solid #E6D5DF;
  border-radius: 18px;
  padding: 14px;
}}
.lux-beauty-infographic .benefit-icon {{
  display: inline-flex;
  width: 34px;
  height: 34px;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: #FFFFFF;
  margin-bottom: 8px;
}}
.lux-beauty-infographic .benefit-card h4,
.lux-beauty-infographic .ingredient-card h4 {{
  margin: 0 0 6px;
  color: #8C6A7C;
  font-size: clamp(15px, 3.8vw, 17px);
}}
.lux-beauty-infographic .benefit-card p,
.lux-beauty-infographic .ingredient-card p,
.lux-beauty-infographic .usage-step p {{
  margin: 0;
  color: #7A6F75;
  font-size: 14px;
}}
.lux-beauty-infographic .ingredient-role {{
  display: inline-block;
  margin-bottom: 8px;
  padding: 4px 10px;
  border-radius: 999px;
  background: #E6D5DF;
  color: #5C4E55;
  font-size: 13px;
}}
.lux-beauty-infographic .usage-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 10px;
}}
.lux-beauty-infographic .usage-step {{
  display: flex;
  gap: 10px;
  align-items: flex-start;
}}
.lux-beauty-infographic .step-num {{
  flex: 0 0 28px;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #A68297;
  color: #FFFFFF;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
}}
.lux-beauty-infographic .split-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 12px;
}}
.lux-beauty-infographic .panel {{
  background: #FFFFFF;
  border: 1px solid #D9C6CC;
  border-radius: 18px;
  padding: 14px;
}}
.lux-beauty-infographic .panel h4 {{
  margin: 0 0 8px;
  color: #8C6A7C;
  font-size: 15px;
}}
.lux-beauty-infographic .panel ul {{
  margin: 0;
  padding: 0 18px 0 0;
  color: #7A6F75;
  font-size: 14px;
}}
.lux-beauty-infographic .takeaway {{
  background: linear-gradient(90deg, #F7F0F3 0%, #FFF9FB 100%);
  border: 1px solid #D1B3C4;
  border-radius: 20px;
  padding: 14px 16px;
  color: #5C4E55;
  font-size: 14px;
}}
@media (max-width: 600px) {{
  .lux-beauty-infographic .hero,
  .lux-beauty-infographic .panel,
  .lux-beauty-infographic .benefit-card,
  .lux-beauty-infographic .ingredient-card,
  .lux-beauty-infographic .usage-step,
  .lux-beauty-infographic .fact-item {{
    padding: 12px;
  }}
}}
@media (max-width: 400px) {{
  .lux-beauty-infographic .benefit-grid,
  .lux-beauty-infographic .usage-grid {{
    grid-template-columns: 1fr;
  }}
}}
</style>
</head>
<body>
<div class="lux-beauty-infographic">
  <section class="hero">
    <h2>{_escape_html(facts.title)}</h2>
    <p>{_escape_html(takeaway)}</p>
    <div class="pill-row">{pill_html}</div>
  </section>
  <section class="section">
    <h3>اطلاعات سریع محصول</h3>
    <div class="facts-grid">{quick_facts}</div>
  </section>
  <section class="section">
    <h3>مزایای کلیدی</h3>
    <div class="benefit-grid">{benefit_cards}</div>
  </section>
  <section class="section">
    <h3>ترکیبات و فرمول فعال</h3>
    <div class="benefit-grid">{ingredient_cards}</div>
  </section>
  <section class="section">
    <h3>روش استفاده</h3>
    <div class="usage-grid">{usage_cards}</div>
  </section>
  <section class="section split-grid">
    <article class="panel">
      <h4>مناسب برای</h4>
      <ul>{suitable}</ul>
    </article>
    <article class="panel">
      <h4>نکات مهم</h4>
      <ul>{cautions}</ul>
    </article>
  </section>
  <section class="takeaway">{_escape_html(takeaway)}</section>
</div>
</body>
</html>"""


def _is_supplement(facts: ProductFacts) -> bool:
    supplement_markers = ("مکمل", "ویتامین", "قرص", "کپسول", "tablet", "capsule")
    blob = f"{facts.product_type} {facts.title}".casefold()
    return any(marker.casefold() in blob for marker in supplement_markers)


def build_table_html(facts: ProductFacts) -> str:
    is_supplement = _is_supplement(facts) and facts.ingredients
    rows = ""
    if is_supplement:
        for name, amount, nrv in facts.ingredients:
            rows += (
                "<tr>"
                f"<td>{_escape_html(name)}</td>"
                f"<td>{_escape_html(amount)}</td>"
                f"<td>{_escape_html(nrv)}</td>"
                "</tr>"
            )
    else:
        spec_rows: list[tuple[str, str, str]] = []
        if facts.quick_facts:
            for label, value in facts.quick_facts:
                spec_rows.append((label, value, ""))
        else:
            spec_rows = [
                ("نام محصول", facts.title, ""),
                ("برند", facts.brand or "—", ""),
                ("نوع", facts.product_type or "—", ""),
                ("فرم", facts.form or "—", ""),
            ]
            if facts.volume:
                spec_rows.append(("حجم/تعداد", facts.volume, ""))
        for spec, detail, note in spec_rows:
            rows += (
                "<tr>"
                f"<td>{_escape_html(spec)}</td>"
                f"<td>{_escape_html(detail)}</td>"
                f"<td>{_escape_html(note)}</td>"
                "</tr>"
            )
        if facts.benefits:
            for title, body in facts.benefits[:3]:
                rows += (
                    "<tr>"
                    f"<td>مزیت</td>"
                    f"<td>{_escape_html(title)}</td>"
                    f"<td>{_escape_html(body)}</td>"
                    "</tr>"
                )
        if facts.usage_steps:
            rows += (
                "<tr>"
                "<td>روش استفاده</td>"
                f"<td colspan=\"2\">{_escape_html('؛ '.join(facts.usage_steps[:3]))}</td>"
                "</tr>"
            )
        if facts.suitable_for:
            rows += (
                "<tr>"
                "<td>مناسب برای</td>"
                f"<td colspan=\"2\">{_escape_html('، '.join(facts.suitable_for[:4]))}</td>"
                "</tr>"
            )
        if facts.cautions:
            rows += (
                "<tr>"
                "<td>نکات احتیاط</td>"
                f"<td colspan=\"2\">{_escape_html('؛ '.join(facts.cautions[:3]))}</td>"
                "</tr>"
            )
    if is_supplement:
        headers = (
            "<th>ترکیب</th><th>مقدار</th><th>درصد نیاز روزانه (NRV)</th>"
        )
    else:
        headers = "<th>مشخصه</th><th>جزئیات</th><th>توضیح</th>"
    return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<style>
.rose-table-block {{
  width: 100%;
  max-width: 750px;
  margin: 0 auto;
  color: #5C4E55;
  font-family: inherit;
  direction: rtl;
}}
.rose-table-block .table-card {{
  background: #FFFFFF;
  border: 1px solid #D9C6CC;
  border-radius: 18px;
  box-shadow: 0 8px 24px rgba(166, 130, 151, 0.1);
  overflow: hidden;
}}
.rose-table-block .table-scroll {{
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}}
.rose-table-block .table-scroll::-webkit-scrollbar {{
  height: 8px;
}}
.rose-table-block .table-scroll::-webkit-scrollbar-track {{
  background: #F7F0F3;
}}
.rose-table-block .table-scroll::-webkit-scrollbar-thumb {{
  background: #A68297;
  border-radius: 999px;
}}
.rose-table-block .rose-table {{
  width: 100%;
  border-collapse: collapse;
  min-width: 520px;
  font-size: 14px;
}}
.rose-table-block .rose-table th {{
  background: #E6D5DF;
  color: #5C4E55;
  text-align: right;
  padding: 12px 14px;
  border-bottom: 1px solid #D9C6CC;
}}
.rose-table-block .rose-table td {{
  text-align: right;
  padding: 12px 14px;
  border-bottom: 1px solid #D9C6CC;
  color: #7A6F75;
  vertical-align: top;
}}
.rose-table-block .rose-table tbody tr:nth-child(even) td {{
  background: #FFF9FB;
}}
.rose-table-block .rose-table tbody tr:hover td {{
  background: #F7F0F3;
}}
@media (max-width: 600px) {{
  .rose-table-block .rose-table {{
    font-size: 13px;
  }}
  .rose-table-block .rose-table th,
  .rose-table-block .rose-table td {{
    padding: 10px 12px;
  }}
}}
</style>
</head>
<body>
<div class="rose-table-block">
  <section class="table-card">
    <div class="table-scroll" aria-label="جدول قابل اسکرول">
      <table class="rose-table">
        <thead>
          <tr>
            {headers}
          </tr>
        </thead>
        <tbody>
          {rows}
        </tbody>
      </table>
    </div>
  </section>
</div>
</body>
</html>"""


def build_faq_html(facts: ProductFacts) -> str:
    items = ""
    for question, answer in facts.faq[:8]:
        items += (
            '<article class="faq-item">'
            f'<button class="faq-question" type="button" aria-expanded="false">'
            f"<span>{_escape_html(question)}</span>"
            '<span class="faq-icon">+</span>'
            "</button>"
            f'<div class="faq-answer"><p>{_escape_html(answer)}</p></div>'
            "</article>"
        )
    return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<style>
.faq-lilac-block {{
  width: 100%;
  max-width: 750px;
  margin: 0 auto;
  color: #5C4E55;
  font-family: inherit;
  direction: rtl;
}}
.faq-lilac-block .faq-card {{
  background: #F7F0F3;
  border: 1px solid #D9C6CC;
  border-radius: 20px;
  padding: clamp(14px, 3vw, 20px);
  box-shadow: 0 8px 22px rgba(166, 130, 151, 0.1);
}}
.faq-lilac-block .faq-title {{
  margin: 0 0 14px;
  color: #A68297;
  font-size: clamp(16px, 4vw, 18px);
}}
.faq-lilac-block .faq-item {{
  background: #FFFFFF;
  border: 1px solid #D9C6CC;
  border-radius: 14px;
  overflow: hidden;
  margin-bottom: 10px;
}}
.faq-lilac-block .faq-question {{
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 16px;
  background: transparent;
  border: 0;
  color: #5C4E55;
  font: inherit;
  text-align: right;
  cursor: pointer;
}}
.faq-lilac-block .faq-question:hover {{
  background: #FFF9FB;
}}
.faq-lilac-block .faq-icon {{
  color: #A68297;
  font-size: 18px;
  line-height: 1;
}}
.faq-lilac-block .faq-answer {{
  max-height: 0;
  overflow: hidden;
  transition: max-height 0.25s ease;
}}
.faq-lilac-block .faq-item.open .faq-answer {{
  max-height: 320px;
}}
.faq-lilac-block .faq-item.open .faq-icon {{
  transform: rotate(45deg);
}}
.faq-lilac-block .faq-answer p {{
  margin: 0;
  padding: 0 16px 14px;
  color: #7A6F75;
  font-size: 14px;
  line-height: 1.9;
}}
</style>
</head>
<body>
<div class="faq-lilac-block">
  <section class="faq-card">
    <h3 class="faq-title">سوالات متداول</h3>
    {items}
  </section>
</div>
<script>
document.querySelectorAll('.faq-lilac-block .faq-question').forEach(function (button) {{
  button.addEventListener('click', function () {{
    var item = button.closest('.faq-item');
    var open = item.classList.contains('open');
    document.querySelectorAll('.faq-lilac-block .faq-item.open').forEach(function (el) {{
      el.classList.remove('open');
      el.querySelector('.faq-question').setAttribute('aria-expanded', 'false');
    }});
    if (!open) {{
      item.classList.add('open');
      button.setAttribute('aria-expanded', 'true');
    }}
  }});
}});
</script>
</body>
</html>"""


def generate_geo_line(facts: ProductFacts) -> str:
    brand = facts.brand or ""
    label = f"{facts.title} {brand}".strip()
    return (
        f"خرید اورجینال {label} آنلاین در ایران با اطمینان از اصالت و کیفیت، "
        "از فروشگاه معتبر زیبایی و مکمل اسلی."
    )


def generate_long_description(facts: ProductFacts) -> str:
    seo_title = generate_seo_title(facts)
    intro = facts.summary or (
        f"{facts.title} با فرمولی متعادل و حرفه‌ای، انتخابی مناسب برای تکمیل "
        "روتین مراقبتی روزانه شماست."
    )
    benefit_lines = "".join(
        f"<li><strong>{_escape_html(title)}:</strong> {_escape_html(body)}</li>"
        for title, body in facts.benefits[:5]
    )
    if not benefit_lines:
        benefit_lines = (
            "<li><strong>کیفیت قابل اعتماد:</strong> "
            "انتخابی حرفه‌ای برای روتین روزانه.</li>"
        )
    usage_lines = "".join(
        f"<li>{_escape_html(step)}</li>" for step in facts.usage_steps[:4]
    )
    if not usage_lines:
        usage_lines = "<li>طبق دستور روی بسته‌بندی یا توصیه متخصص استفاده کنید.</li>"
    return (
        f"<h2>{_escape_html(seo_title)}</h2>"
        f"<p>{_escape_html(intro)}</p>"
        f"<p>{_escape_html(generate_geo_line(facts))}</p>"
        f"<h3>مزایای اسلی</h3><ul>{benefit_lines}</ul>"
        f"<h3>راهنمای استفاده</h3><ol>{usage_lines}</ol>"
    )


def build_full_description(
    long_html: str,
    table_html: str,
    faq_html: str,
) -> str:
    return f"{long_html}\n{table_html}\n{faq_html}"


def build_description(facts: ProductFacts) -> ProductDescription:
    seo_title = generate_seo_title(facts)
    long_html = generate_long_description(facts)
    table_html = build_table_html(facts)
    faq_html = build_faq_html(facts)
    return ProductDescription(
        woo_product_id=facts.woo_product_id,
        code=facts.code,
        title=facts.title,
        short_description=generate_short_description(facts),
        description=long_html,
        infographic=build_infographic_html(facts),
        table_html=table_html,
        faq_html=faq_html,
        seo_title=seo_title,
        full_description=build_full_description(long_html, table_html, faq_html),
    )


def _escape_html(value: str) -> str:
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _header_map(headers: tuple[Any, ...]) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for index, header in enumerate(headers):
        key = _cell_text(header).casefold()
        if key:
            mapping[key] = index
    return mapping


def read_sync_report_products(path: str | Path) -> list[ProductFacts]:
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"Sync report not found: {source}")

    workbook = load_workbook(source, read_only=True, data_only=True)
    try:
        sheet = workbook["Results"] if "Results" in workbook.sheetnames else workbook.worksheets[0]
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            return []
        headers = _header_map(rows[0])
        products: list[ProductFacts] = []
        seen: set[str] = set()
        for row in rows[1:]:
            title = _pick(row, headers, {"title", "نام کالا"})
            if not title:
                continue
            product_type = _pick(row, headers, {"product_type"})
            if product_type == "variation":
                continue
            woo_id = _pick(row, headers, {"woo_product_id"})
            code = _pick(row, headers, {"code", "کد کالا"})
            dedupe_key = f"{woo_id}:{title}"
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)
            products.append(
                ProductFacts(
                    title=title,
                    woo_product_id=woo_id or None,
                    code=code,
                    product_type=product_type,
                )
            )
        return products
    finally:
        workbook.close()


def read_catalog_products(path: str | Path) -> list[ProductFacts]:
    source = Path(path)
    workbook = load_workbook(source, read_only=True, data_only=True)
    try:
        sheet = workbook.worksheets[0]
        rows = list(sheet.iter_rows(values_only=True))
        headers = _header_map(rows[0])
        products: list[ProductFacts] = []
        seen: set[str] = set()
        for row in rows[1:]:
            title = _pick(row, headers, {"نام کالا", "title"})
            if not title:
                continue
            attr_name = _pick(row, headers, {"تنوع", "attribute_name"})
            attr_value = _pick(row, headers, {"مقدار تنوع", "attribute_value"})
            if attr_name and attr_value:
                continue
            code = _pick(row, headers, {"کد کالا", "code"})
            dedupe_key = code or title
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)
            products.append(ProductFacts(title=title, code=code))
        return products
    finally:
        workbook.close()


def _pick(row: tuple[Any, ...], headers: dict[str, int], aliases: set[str]) -> str:
    for alias in aliases:
        index = headers.get(alias.casefold())
        if index is None or index >= len(row):
            continue
        value = _cell_text(row[index])
        if value:
            return value
    return ""


def _description_key(item: ProductDescription) -> str:
    return item.code or item.title


def read_descriptions_report(path: str | Path) -> dict[str, ProductDescription]:
    source = Path(path)
    if not source.is_file():
        return {}
    workbook = load_workbook(source, read_only=True, data_only=True)
    try:
        sheet = workbook.worksheets[0]
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            return {}
        headers = _header_map(rows[0])
        is_simple = "product_name" in headers or "sku" in headers
        results: dict[str, ProductDescription] = {}
        for row in rows[1:]:
            if is_simple:
                title = _pick(row, headers, {"product_name", "title"})
                if not title:
                    continue
                code = _pick(row, headers, {"sku", "code"})
                full_desc = _pick(row, headers, {"full_description"})
                item = ProductDescription(
                    woo_product_id=None,
                    code=code,
                    title=title,
                    short_description=_pick(row, headers, {"short_description"}),
                    description="",
                    infographic="",
                    table_html="",
                    faq_html="",
                    seo_title="",
                    status="generated",
                    notes="",
                    full_description=full_desc,
                )
                results[_description_key(item)] = item
            else:
                title = _pick(row, headers, {"title"})
                if not title:
                    continue
                desc = ProductDescription(
                    woo_product_id=_pick(row, headers, {"woo_product_id"}) or None,
                    code=_pick(row, headers, {"code"}),
                    title=title,
                    short_description=_pick(row, headers, {"short_description"}),
                    description=_pick(row, headers, {"description"}),
                    infographic=_pick(row, headers, {"infographic"}),
                    table_html=_pick(row, headers, {"table_html"}),
                    faq_html=_pick(row, headers, {"faq_html"}),
                    seo_title=_pick(row, headers, {"seo_title"}),
                    status=_pick(row, headers, {"status"}) or "generated",
                    notes=_pick(row, headers, {"notes"}),
                )
                if not desc.full_description:
                    desc.full_description = desc.ensure_full_description()
                results[_description_key(desc)] = desc
        return results
    finally:
        workbook.close()


def write_descriptions_report(
    path: str | Path,
    descriptions: list[ProductDescription],
    *,
    input_path: str | Path | None = None,
    simple: bool = True,
) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Descriptions"
    sheet.sheet_view.rightToLeft = True
    sheet.freeze_panes = "A2"

    if simple:
        sheet.append(SIMPLE_REPORT_HEADERS)
        header_fill = PatternFill("solid", fgColor="D9EAF7")
        for cell in sheet[1]:
            cell.font = Font(bold=True)
            cell.fill = header_fill
        for item in descriptions:
            sheet.append(
                [
                    item.code,
                    item.title,
                    item.short_description,
                    item.ensure_full_description(),
                ]
            )
        widths = [18, 48, 50, 80]
    else:
        sheet.append(DESCRIPTION_HEADERS)
        header_fill = PatternFill("solid", fgColor="D9EAF7")
        for cell in sheet[1]:
            cell.font = Font(bold=True)
            cell.fill = header_fill
        for item in descriptions:
            sheet.append(
                [
                    item.woo_product_id,
                    item.code,
                    item.title,
                    item.short_description,
                    item.description,
                    item.infographic,
                    item.table_html,
                    item.faq_html,
                    item.seo_title,
                    item.status,
                    item.notes,
                ]
            )
        widths = [16, 16, 42, 40, 50, 20, 20, 20, 36, 12, 30]

    for index, width in enumerate(widths, start=1):
        col = chr(64 + index) if index <= 26 else "A" + chr(64 + index - 26)
        sheet.column_dimensions[col].width = width

    if input_path:
        summary = workbook.create_sheet("Summary")
        summary.append(["metric", "value"])
        summary.append(["input", str(input_path)])
        summary.append(["output", str(destination)])
        summary.append(["total_descriptions", len(descriptions)])

    workbook.save(destination)
    return destination


def merge_descriptions(
    existing: dict[str, ProductDescription],
    new_items: list[ProductDescription],
) -> list[ProductDescription]:
    merged = dict(existing)
    for item in new_items:
        merged[_description_key(item)] = item
    return sorted(merged.values(), key=lambda row: (_slug_words(row.code), _slug_words(row.title)))


def default_paths(base_dir: Path | None = None) -> tuple[Path, Path, Path]:
    root = base_dir or Path(__file__).resolve().parents[2] / "data"
    return (
        root / "sync-report.xlsx",
        root / "catalog.xlsx",
        root / "descriptions-report.xlsx",
    )


def load_products_from_catalog(catalog: Path) -> list[ProductFacts]:
    return read_catalog_products(catalog)


def load_pending_products(
    *,
    sync_report: Path,
    catalog: Path,
    descriptions_report: Path,
    limit: int | None = None,
    all_products: bool = False,
    force: bool = False,
) -> list[ProductFacts]:
    if catalog.is_file() and (all_products or not sync_report.is_file()):
        products = read_catalog_products(catalog)
    else:
        products = read_sync_report_products(sync_report)
        if not products and catalog.is_file():
            products = read_catalog_products(catalog)

    if not force:
        existing = (
            read_descriptions_report(descriptions_report)
            if descriptions_report.is_file()
            else {}
        )
        products = [
            product
            for product in products
            if _description_key_from_facts(product) not in existing
        ]
    if limit is not None and not all_products:
        products = products[:limit]
    return products


def _description_key_from_facts(product: ProductFacts) -> str:
    return product.code or product.title


def build_parser() -> argparse.ArgumentParser:
    sync_report, catalog, descriptions_report = default_paths()
    parser = argparse.ArgumentParser(
        description="Generate Persian WooCommerce product descriptions from sync report or catalog.",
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
        help="Fallback catalog workbook when sync report is empty",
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
        default=20,
        help="Maximum number of pending products to list for generation",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    pending = load_pending_products(
        sync_report=args.sync_report,
        catalog=args.catalog,
        descriptions_report=args.output,
        limit=args.limit,
    )
    if not pending:
        print("No pending products found.")
        return 0
    print(f"Pending products: {len(pending)}")
    for product in pending:
        label = product.woo_product_id or product.code or "-"
        print(f"- {product.title} ({label})")
    print(f"Output report: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
