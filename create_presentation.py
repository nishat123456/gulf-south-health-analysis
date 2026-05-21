#!/usr/bin/env python3.11
"""
Generate presentation slides for Gulf South Center Hack-a-thon 2026 Round 1.
Creates a polished PowerPoint with embedded visualizations.
"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
import os

BASE = os.path.dirname(os.path.abspath(__file__))
VIZ = os.path.join(BASE, "visualizations")
OUT = os.path.join(BASE, "Presentation.pptx")

# Design constants
DARK_BG = RGBColor(0x1a, 0x1a, 0x2e)
ACCENT_RED = RGBColor(0xc0, 0x39, 0x2b)
ACCENT_ORANGE = RGBColor(0xe6, 0x7e, 0x22)
ACCENT_GREEN = RGBColor(0x27, 0xae, 0x60)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_GRAY = RGBColor(0xCC, 0xCC, 0xCC)
SOFT_WHITE = RGBColor(0xF0, 0xF0, 0xF0)
TITLE_BLUE = RGBColor(0x2e, 0x86, 0xc1)
GRADIENT_START = RGBColor(0x0f, 0x0f, 0x23)
GRADIENT_END = RGBColor(0x1a, 0x1a, 0x3e)


def set_slide_bg(slide, color):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_text_box(slide, left, top, width, height, text, font_size=18,
                 color=WHITE, bold=False, alignment=PP_ALIGN.LEFT,
                 font_name="Calibri"):
    txbox = slide.shapes.add_textbox(Inches(left), Inches(top),
                                     Inches(width), Inches(height))
    tf = txbox.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(font_size)
    p.font.color.rgb = color
    p.font.bold = bold
    p.font.name = font_name
    p.alignment = alignment
    return tf


def add_paragraph(tf, text, font_size=16, color=WHITE, bold=False,
                  font_name="Calibri", space_before=Pt(6)):
    p = tf.add_paragraph()
    p.text = text
    p.font.size = Pt(font_size)
    p.font.color.rgb = color
    p.font.bold = bold
    p.font.name = font_name
    p.space_before = space_before
    return p


def add_shape_accent(slide, left, top, width, height, color):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(left), Inches(top),
        Inches(width), Inches(height)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    return shape


def create_presentation():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # ════════════════════════════════════════════════════════════════════════
    # SLIDE 1: Title / The Problem
    # ════════════════════════════════════════════════════════════════════════
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank
    set_slide_bg(slide, DARK_BG)

    # Accent bar at top
    add_shape_accent(slide, 0, 0, 13.333, 0.08, ACCENT_RED)

    # Title
    add_text_box(slide, 0.8, 0.6, 11.5, 1.0,
                 "Mississippi County Health Vulnerability Analysis",
                 font_size=38, color=WHITE, bold=True, font_name="Calibri")

    add_text_box(slide, 0.8, 1.5, 11.5, 0.6,
                 "Gulf South Center Hack-a-thon 2026 — Round 1  |  Mustaqim Nishat",
                 font_size=18, color=LIGHT_GRAY, font_name="Calibri")

    # Divider line
    add_shape_accent(slide, 0.8, 2.2, 4.0, 0.04, ACCENT_RED)

    # Key contrast stat
    tf = add_text_box(slide, 0.8, 2.8, 7.0, 3.5, "", font_size=16, color=WHITE)
    tf.paragraphs[0].text = ""

    p = add_paragraph(tf, "Holmes County", font_size=30, color=ACCENT_RED, bold=True, space_before=Pt(0))
    p = add_paragraph(tf, "21% Diabetes Rate  ·  50% Poverty  ·  SVI 0.80", font_size=18, color=SOFT_WHITE, space_before=Pt(4))

    p = add_paragraph(tf, "", font_size=12, space_before=Pt(20))
    p = add_paragraph(tf, "Rankin County", font_size=30, color=ACCENT_GREEN, bold=True, space_before=Pt(0))
    p = add_paragraph(tf, "10.7% Diabetes Rate  ·  17% Poverty  ·  SVI 0.26", font_size=18, color=SOFT_WHITE, space_before=Pt(4))

    p = add_paragraph(tf, "", font_size=12, space_before=Pt(24))
    p = add_paragraph(tf, "Same state. 60 miles apart.", font_size=24, color=WHITE, bold=True, space_before=Pt(0))
    p = add_paragraph(tf, "Which communities are most at risk — and is healthcare reaching them?", font_size=18, color=LIGHT_GRAY, space_before=Pt(10))

    # Right side: key numbers
    add_shape_accent(slide, 8.5, 2.6, 4.2, 4.2, RGBColor(0x22, 0x22, 0x3e))

    tf2 = add_text_box(slide, 8.8, 2.8, 3.6, 4.0, "", font_size=14)
    tf2.paragraphs[0].text = ""

    stats = [
        ("82", "Mississippi counties analyzed"),
        ("3", "CDC/HRSA datasets integrated"),
        ("16", "Double-burden counties identified"),
        ("0.46", "Highest compound burden score"),
    ]
    for num, desc in stats:
        add_paragraph(tf2, num, font_size=36, color=ACCENT_RED, bold=True, space_before=Pt(12))
        add_paragraph(tf2, desc, font_size=13, color=LIGHT_GRAY, space_before=Pt(0))

    # ════════════════════════════════════════════════════════════════════════
    # SLIDE 2: The Data System
    # ════════════════════════════════════════════════════════════════════════
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, DARK_BG)
    add_shape_accent(slide, 0, 0, 13.333, 0.08, TITLE_BLUE)

    add_text_box(slide, 0.8, 0.4, 11.5, 0.7,
                 "Data System & Schema Design",
                 font_size=32, color=WHITE, bold=True)

    add_text_box(slide, 0.8, 1.1, 11.5, 0.4,
                 "Three CDC/HRSA datasets joined on county FIPS into a normalized SQLite database",
                 font_size=16, color=LIGHT_GRAY)

    add_shape_accent(slide, 0.8, 1.7, 3.0, 0.04, TITLE_BLUE)

    # Dataset boxes
    datasets = [
        ("CDC PLACES 2024", "13 health measures\n82 counties\nAge-adjusted prevalence", "data.cdc.gov API", ACCENT_RED),
        ("CDC SVI 2022", "4 vulnerability themes\n875 tracts → 82 counties\nAggregated by FIPS", "svi.cdc.gov", ACCENT_ORANGE),
        ("HRSA HPSA 2024", "Shortage designations\n3 disciplines\nScore 0–25", "data.hrsa.gov", TITLE_BLUE),
    ]

    for i, (name, details, source, color) in enumerate(datasets):
        x = 0.8 + i * 4.2
        add_shape_accent(slide, x, 2.1, 3.8, 2.4, RGBColor(0x22, 0x22, 0x3e))
        add_shape_accent(slide, x, 2.1, 3.8, 0.06, color)
        add_text_box(slide, x + 0.2, 2.3, 3.4, 0.5, name, font_size=18, color=color, bold=True)
        add_text_box(slide, x + 0.2, 2.8, 3.4, 1.2, details, font_size=13, color=SOFT_WHITE)
        add_text_box(slide, x + 0.2, 4.1, 3.4, 0.3, source, font_size=11, color=LIGHT_GRAY)

    # Schema diagram area
    add_text_box(slide, 0.8, 4.8, 5.5, 0.5,
                 "Relational Schema (5 tables + 1 view)",
                 font_size=18, color=WHITE, bold=True)

    schema_text = (
        "counties (fips PK)  →  places_health (fips FK, measure_id, data_value)\n"
        "                    →  svi (fips PK FK, rpl_themes, ep_pov150, ...)\n"
        "                    →  county_clusters (fips PK FK, cluster)\n"
        "                    →  shortage_areas (fips PK FK, composite_shortage_score)\n"
        "                    →  VIEW: county_burden (unified health + vulnerability)"
    )
    add_text_box(slide, 0.8, 5.3, 6.0, 1.8, schema_text, font_size=12,
                 color=SOFT_WHITE, font_name="Consolas")

    # SQL techniques
    add_text_box(slide, 7.5, 4.8, 5.2, 0.5,
                 "SQL Techniques Demonstrated",
                 font_size=18, color=WHITE, bold=True)

    tf3 = add_text_box(slide, 7.5, 5.3, 5.2, 2.0, "", font_size=13, color=SOFT_WHITE)
    tf3.paragraphs[0].text = ""
    techniques = [
        "✦  CTEs (Common Table Expressions)",
        "✦  Window functions: RANK(), NTILE(4)",
        "✦  Conditional aggregation (pivot long → wide)",
        "✦  Compound scoring formulas in SELECT",
        "✦  Multi-table JOINs with LEFT JOIN",
        "✦  CREATE VIEW for reusable analysis",
    ]
    for t in techniques:
        add_paragraph(tf3, t, font_size=13, color=SOFT_WHITE, space_before=Pt(4))

    # ════════════════════════════════════════════════════════════════════════
    # SLIDE 3: Finding 1 — The Delta Dominates (side-by-side maps)
    # ════════════════════════════════════════════════════════════════════════
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, DARK_BG)
    add_shape_accent(slide, 0, 0, 13.333, 0.08, ACCENT_RED)

    add_text_box(slide, 0.8, 0.4, 11.5, 0.7,
                 "Finding 1: The Delta Corridor Dominates Every Health Metric",
                 font_size=30, color=WHITE, bold=True)

    add_text_box(slide, 0.8, 1.0, 11.5, 0.4,
                 "The same counties that carry the highest disease burden are also the most socially vulnerable — this is structural, not coincidental",
                 font_size=15, color=LIGHT_GRAY)

    add_shape_accent(slide, 0.8, 1.55, 3.0, 0.04, ACCENT_RED)

    # Embed diabetes map
    diabetes_img = os.path.join(VIZ, "01_diabetes_map.png")
    if os.path.exists(diabetes_img):
        slide.shapes.add_picture(diabetes_img, Inches(0.5), Inches(1.9),
                                 width=Inches(5.8), height=Inches(4.5))

    # Embed SVI map
    svi_img = os.path.join(VIZ, "02_svi_map.png")
    if os.path.exists(svi_img):
        slide.shapes.add_picture(svi_img, Inches(6.5), Inches(1.9),
                                 width=Inches(5.8), height=Inches(4.5))

    # Labels
    add_text_box(slide, 0.5, 6.5, 5.8, 0.5,
                 "Diabetes Prevalence (%) — CDC PLACES 2024",
                 font_size=13, color=LIGHT_GRAY, alignment=PP_ALIGN.CENTER)
    add_text_box(slide, 6.5, 6.5, 5.8, 0.5,
                 "Social Vulnerability Index — CDC SVI 2022",
                 font_size=13, color=LIGHT_GRAY, alignment=PP_ALIGN.CENTER)

    # Key stats at bottom
    tf4 = add_text_box(slide, 0.8, 7.0, 11.5, 0.4, "", font_size=13, color=SOFT_WHITE)
    tf4.paragraphs[0].text = "MS avg diabetes: 14.8% (US ~11%)  |  MS avg obesity: 42.8% (US ~35%)  |  Holmes County: 21% diabetes, 50% poverty"
    tf4.paragraphs[0].font.color.rgb = ACCENT_ORANGE

    # ════════════════════════════════════════════════════════════════════════
    # SLIDE 4: Finding 2 — The Double-Burden Counties (MAIN FINDING)
    # ════════════════════════════════════════════════════════════════════════
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, DARK_BG)
    add_shape_accent(slide, 0, 0, 13.333, 0.08, ACCENT_RED)

    add_text_box(slide, 0.8, 0.3, 11.5, 0.7,
                 "Core Finding: 16 Double-Burden Counties",
                 font_size=34, color=WHITE, bold=True)

    add_text_box(slide, 0.8, 1.0, 6.5, 0.8,
                 "Counties in the worst quartile for BOTH chronic disease\nAND social vulnerability — identified via NTILE(4) window functions",
                 font_size=15, color=LIGHT_GRAY)

    add_shape_accent(slide, 0.8, 1.8, 3.0, 0.04, ACCENT_RED)

    # Compound burden map (hero image)
    compound_img = os.path.join(VIZ, "05_compound_burden_map.png")
    if os.path.exists(compound_img):
        slide.shapes.add_picture(compound_img, Inches(0.3), Inches(2.0),
                                 width=Inches(7.0), height=Inches(5.2))

    # Right panel: methodology + key numbers
    add_shape_accent(slide, 7.8, 2.0, 5.0, 5.2, RGBColor(0x22, 0x22, 0x3e))

    tf5 = add_text_box(slide, 8.0, 2.2, 4.6, 5.0, "", font_size=14)
    tf5.paragraphs[0].text = ""

    add_paragraph(tf5, "Compound Burden Score", font_size=20, color=ACCENT_RED, bold=True, space_before=Pt(0))
    add_paragraph(tf5, "score = (disease_avg / 100) × (1 + SVI)", font_size=13, color=SOFT_WHITE, space_before=Pt(6))
    add_paragraph(tf5, "Multiplies disease prevalence by a vulnerability\namplifier — high disease + low capacity to respond.", font_size=12, color=LIGHT_GRAY, space_before=Pt(4))

    add_paragraph(tf5, "", font_size=8, space_before=Pt(12))
    add_paragraph(tf5, "Sharkey County — Highest Score", font_size=16, color=ACCENT_ORANGE, bold=True, space_before=Pt(0))
    add_paragraph(tf5, "Compound burden: 0.46", font_size=14, color=WHITE, space_before=Pt(4))
    add_paragraph(tf5, "24% chronic disease prevalence", font_size=13, color=SOFT_WHITE, space_before=Pt(2))
    add_paragraph(tf5, "SVI: 0.928 (92nd percentile nationally)", font_size=13, color=SOFT_WHITE, space_before=Pt(2))

    add_paragraph(tf5, "", font_size=8, space_before=Pt(14))
    add_paragraph(tf5, "16 of 82 counties (19.5%)", font_size=18, color=WHITE, bold=True, space_before=Pt(0))
    add_paragraph(tf5, "face compounding crises of health\nand vulnerability simultaneously", font_size=13, color=LIGHT_GRAY, space_before=Pt(4))

    add_paragraph(tf5, "", font_size=8, space_before=Pt(10))
    add_paragraph(tf5, "These are the counties that should receive\npriority in any healthcare resource\nallocation decision.", font_size=14, color=ACCENT_GREEN, bold=True, space_before=Pt(0))

    # ════════════════════════════════════════════════════════════════════════
    # SLIDE 5: Clustering + Access Gap
    # ════════════════════════════════════════════════════════════════════════
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, DARK_BG)
    add_shape_accent(slide, 0, 0, 13.333, 0.08, ACCENT_ORANGE)

    add_text_box(slide, 0.8, 0.3, 11.5, 0.7,
                 "K-Means Clustering & Healthcare Access Gap",
                 font_size=30, color=WHITE, bold=True)

    add_text_box(slide, 0.8, 0.95, 11.5, 0.4,
                 "ML-driven risk classification confirms the structural pattern — the healthcare system is least accessible where it is most needed",
                 font_size=15, color=LIGHT_GRAY)

    add_shape_accent(slide, 0.8, 1.45, 3.0, 0.04, ACCENT_ORANGE)

    # Cluster map
    cluster_img = os.path.join(VIZ, "08_cluster_map.png")
    if os.path.exists(cluster_img):
        slide.shapes.add_picture(cluster_img, Inches(0.3), Inches(1.7),
                                 width=Inches(6.2), height=Inches(4.8))

    add_text_box(slide, 0.3, 6.6, 6.2, 0.4,
                 "K-Means (k=4) on 8 health + vulnerability features",
                 font_size=12, color=LIGHT_GRAY, alignment=PP_ALIGN.CENTER)

    # Right panel: cluster details + access gap
    add_shape_accent(slide, 7.0, 1.7, 5.8, 2.3, RGBColor(0x22, 0x22, 0x3e))

    tf6 = add_text_box(slide, 7.2, 1.8, 5.4, 2.2, "", font_size=14)
    tf6.paragraphs[0].text = ""

    add_paragraph(tf6, "4 Risk Tiers Identified", font_size=18, color=ACCENT_ORANGE, bold=True, space_before=Pt(0))

    clusters = [
        ("🔴 Critical Need", "— Delta corridor, highest disease + vulnerability"),
        ("🟠 High Burden", "— Elevated disease, moderate vulnerability"),
        ("🟡 Moderate Burden", "— Average state levels"),
        ("🟢 Lower Burden", "— Below-average disease, lower vulnerability"),
    ]
    for label, desc in clusters:
        add_paragraph(tf6, f"{label}  {desc}", font_size=12, color=SOFT_WHITE, space_before=Pt(4))

    add_paragraph(tf6, "Silhouette score: 0.29 (acceptable for continuous geographic data)", font_size=11, color=LIGHT_GRAY, space_before=Pt(8))

    # Access gap section
    add_shape_accent(slide, 7.0, 4.2, 5.8, 2.7, RGBColor(0x22, 0x22, 0x3e))

    tf7 = add_text_box(slide, 7.2, 4.3, 5.4, 2.6, "", font_size=14)
    tf7.paragraphs[0].text = ""

    add_paragraph(tf7, "Healthcare Access Gap", font_size=18, color=ACCENT_RED, bold=True, space_before=Pt(0))
    add_paragraph(tf7, "Issaquena County — Worst Access Gap", font_size=14, color=WHITE, bold=True, space_before=Pt(10))
    add_paragraph(tf7, "• 20% of adults: no doctor visit in past year", font_size=13, color=SOFT_WHITE, space_before=Pt(4))
    add_paragraph(tf7, "• 22.9% average chronic disease burden", font_size=13, color=SOFT_WHITE, space_before=Pt(2))
    add_paragraph(tf7, "• SVI: 0.884 (88th percentile nationally)", font_size=13, color=SOFT_WHITE, space_before=Pt(2))

    add_paragraph(tf7, "", font_size=6, space_before=Pt(8))
    add_paragraph(tf7, "The counties that need healthcare the most\nare the counties least connected to it.", font_size=14, color=ACCENT_ORANGE, bold=True, space_before=Pt(0))

    # ════════════════════════════════════════════════════════════════════════
    # SLIDE 6: Conclusions & Recommendations
    # ════════════════════════════════════════════════════════════════════════
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, DARK_BG)
    add_shape_accent(slide, 0, 0, 13.333, 0.08, ACCENT_GREEN)

    add_text_box(slide, 0.8, 0.4, 11.5, 0.7,
                 "Conclusions & Policy Implications",
                 font_size=32, color=WHITE, bold=True)

    add_shape_accent(slide, 0.8, 1.1, 3.0, 0.04, ACCENT_GREEN)

    # Left column: findings summary
    tf8 = add_text_box(slide, 0.8, 1.5, 5.5, 5.5, "", font_size=14)
    tf8.paragraphs[0].text = ""

    add_paragraph(tf8, "Key Findings", font_size=22, color=ACCENT_GREEN, bold=True, space_before=Pt(0))

    findings = [
        ("16 double-burden counties", "Worst quartile for BOTH chronic disease AND social vulnerability"),
        ("The Delta is the epicenter", "All 15 highest-burden counties are in the Mississippi Delta corridor"),
        ("Access gap inverts care delivery", "Counties with highest disease have lowest doctor visit rates + highest uninsured"),
        ("Mental health tracks with poverty", "2 percentage point gap between most and least vulnerable quartiles"),
        ("Physical inactivity = largest spread", "20.6 pp county spread — most geographically targeted intervention opportunity"),
    ]
    for title, desc in findings:
        add_paragraph(tf8, f"▸  {title}", font_size=14, color=WHITE, bold=True, space_before=Pt(12))
        add_paragraph(tf8, f"    {desc}", font_size=12, color=LIGHT_GRAY, space_before=Pt(2))

    # Right column: recommendations + tech summary
    add_shape_accent(slide, 7.0, 1.5, 5.8, 3.0, RGBColor(0x22, 0x22, 0x3e))

    tf9 = add_text_box(slide, 7.2, 1.6, 5.4, 2.8, "", font_size=14)
    tf9.paragraphs[0].text = ""

    add_paragraph(tf9, "Recommendations", font_size=20, color=ACCENT_GREEN, bold=True, space_before=Pt(0))
    recs = [
        "Prioritize the 16 double-burden counties for resource allocation",
        "Deploy mobile health units and community health workers to Delta corridor",
        "Integrate behavioral health into primary care in high-vulnerability counties",
        "Target physical activity interventions to highest-spread counties",
    ]
    for r in recs:
        add_paragraph(tf9, f"→  {r}", font_size=12, color=SOFT_WHITE, space_before=Pt(6))

    # Technical summary box
    add_shape_accent(slide, 7.0, 4.7, 5.8, 2.5, RGBColor(0x22, 0x22, 0x3e))

    tf10 = add_text_box(slide, 7.2, 4.8, 5.4, 2.3, "", font_size=14)
    tf10.paragraphs[0].text = ""

    add_paragraph(tf10, "Technical Summary", font_size=18, color=TITLE_BLUE, bold=True, space_before=Pt(0))
    tech = [
        "3 datasets: CDC PLACES + CDC SVI + HRSA HPSA",
        "5-table SQLite database with FK constraints + VIEW",
        "6 analytical SQL queries (CTEs, NTILE, RANK)",
        "K-Means clustering (k=4) with PCA visualization",
        "10 interactive visualizations + Streamlit dashboard",
        "Fully reproducible ETL pipeline (9 scripts)",
    ]
    for t in tech:
        add_paragraph(tf10, f"✓  {t}", font_size=12, color=SOFT_WHITE, space_before=Pt(4))

    # Bottom attribution
    add_text_box(slide, 0.8, 7.0, 11.5, 0.4,
                 "Mustaqim Nishat  |  Gulf South Center Hack-a-thon 2026  |  Database: db/ms_health.db  |  Dashboard: streamlit run app.py",
                 font_size=12, color=LIGHT_GRAY, alignment=PP_ALIGN.CENTER)

    # ════════════════════════════════════════════════════════════════════════
    # Save
    # ════════════════════════════════════════════════════════════════════════
    prs.save(OUT)
    print(f"Presentation saved to: {OUT}")
    print(f"Slides: 6")


if __name__ == "__main__":
    create_presentation()
