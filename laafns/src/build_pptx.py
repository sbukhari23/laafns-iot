"""Build the presentation (16:9): native diagrams and charts from results/*.csv."""
import hugepage_fix  # noqa: F401
import os
import numpy as np
import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION, XL_TICK_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt
from data import make_dataset
from detection import Detector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
F, R = f"{ROOT}/figures", f"{ROOT}/results"
runs = pd.read_csv(f"{R}/runs.csv")
red = pd.read_csv(f"{R}/reduction.csv")
det = pd.read_csv(f"{R}/detection.csv")
sens = pd.read_csv(f"{R}/sensitivity.csv")
ov = pd.read_csv(f"{R}/overhead_scaling.csv")
emu = pd.read_csv(f"{R}/emulation_vs_sim.csv").set_index("policy")

rgb = lambda h: RGBColor.from_string(h)
INK, SLATE, MUTED, LINE = rgb("141B2D"), rgb("4A5468"), rgb("8A93A6"), rgb("D9DDE6")
PAPER, WHITE, AMBER, AMBER_SOFT = rgb("F6F7F9"), rgb("FFFFFF"), rgb("F2A81D"), rgb("FDF0D5")
CORAL, CORAL_SOFT, NIGHT, ICE = rgb("D9482B"), rgb("FBE3DD"), rgb("222C45"), rgb("C9D1E3")
POL = ["Random", "Nearest", "Least-loaded", "LAA-FNS"]
PCOL = {"Random": rgb("C3CAD8"), "Nearest": rgb("8C97AD"), "Least-loaded": rgb("34436A"), "LAA-FNS": AMBER}
HEAD, BODY = "Segoe UI Semibold", "Segoe UI"
SCEN = list(dict.fromkeys(runs.scenario))
HET = [s for s in SCEN if s != "Similar nodes"]

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)


# ---------------------------------------------------------------- primitives
def box(s, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE, lw=1.25, radius=None):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid(); sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line; sh.line.width = Pt(lw)
    if radius is not None:
        sh.adjustments[0] = radius
    sh.shadow.inherit = False
    return sh


def card(s, x, y, w, h, fill=WHITE, line=LINE):
    return box(s, x, y, w, h, fill, line, MSO_SHAPE.ROUNDED_RECTANGLE, 1, min(0.5, 0.12 / min(w, h)))


def text(s, x, y, w, h, t, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, font=BODY, gap=4):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, line in enumerate(t if isinstance(t, list) else [t]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align; p.space_after = Pt(gap)
        r = p.add_run(); r.text = line
        f = r.font; f.size = Pt(size); f.bold = bold; f.color.rgb = color; f.name = font
    return tb


def connector(s, x1, y1, x2, y2, color=SLATE, width=1.75, arrow=True, dash=False):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color; c.line.width = Pt(width)
    if dash:
        c.line.dash_style = 4
    if arrow:
        ln = c.line._get_or_add_ln()
        end = ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"})
        ln.append(end)
    return c


def new_slide(title=None, kicker=None, dark=False):
    s = prs.slides.add_slide(prs.slide_layouts[5])          # "Title Only": titles show in outline view
    bg = s.background.fill; bg.solid(); bg.fore_color.rgb = INK if dark else PAPER
    ph = s.shapes.title
    if title is None:
        ph._element.getparent().remove(ph._element)
    else:
        ph.left, ph.top, ph.width, ph.height = Inches(0.7), Inches(0.68), Inches(12), Inches(0.7)
        tf = ph.text_frame; tf.text = title; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.TOP
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        p = tf.paragraphs[0]; p.alignment = PP_ALIGN.LEFT
        f = p.runs[0].font; f.size = Pt(30); f.name = HEAD; f.color.rgb = WHITE if dark else INK
    n = len(prs.slides)
    if kicker:
        box(s, 0.7, 0.34, 0.16, 0.22, AMBER, shape=MSO_SHAPE.LIGHTNING_BOLT)
        text(s, 0.95, 0.32, 8, 0.3, kicker.upper(), 12, AMBER if dark else SLATE, True)
    if n > 1:
        text(s, 0.7, 7.05, 8, 0.25, "LAA-FNS  |  CS-335 IoT  |  Team The NextStep", 10, MUTED)
        text(s, 11.9, 7.05, 0.75, 0.25, str(n), 10, MUTED, align=PP_ALIGN.RIGHT)
    return s


def takeaway(s, t, y=6.3):
    card(s, 0.7, y, 11.95, 0.6, AMBER_SOFT, None)
    box(s, 0.92, y + 0.14, 0.22, 0.32, AMBER, shape=MSO_SHAPE.LIGHTNING_BOLT)
    text(s, 1.3, y, 11.2, 0.6, t, 15, INK, anchor=MSO_ANCHOR.MIDDLE)


# ---------------------------------------------------------------- icons drawn from shapes
def house(s, x, y, k=1.0, body=ICE, roof=AMBER):
    box(s, x, y, 0.8 * k, 0.34 * k, roof, shape=MSO_SHAPE.ISOSCELES_TRIANGLE)
    box(s, x + 0.08 * k, y + 0.34 * k, 0.64 * k, 0.45 * k, body)
    box(s, x + 0.3 * k, y + 0.52 * k, 0.2 * k, 0.27 * k, INK)


def meter(s, x, y, k=1.0, body=WHITE, edge=SLATE):
    box(s, x, y, 0.5 * k, 0.62 * k, body, edge, MSO_SHAPE.ROUNDED_RECTANGLE)
    box(s, x + 0.1 * k, y + 0.09 * k, 0.3 * k, 0.18 * k, AMBER)
    box(s, x + 0.17 * k, y + 0.36 * k, 0.16 * k, 0.16 * k, None, edge, MSO_SHAPE.OVAL)


def transformer(s, x, y, k=1.0, color=AMBER):
    for dx in (0, 0.38):
        box(s, x + dx * k, y, 0.66 * k, 0.66 * k, None, color, MSO_SHAPE.OVAL, 3)


def server(s, x, y, k=1.0, body=NIGHT, led=AMBER):
    for i in range(3):
        box(s, x, y + i * 0.2 * k, 0.62 * k, 0.17 * k, body)
        box(s, x + 0.46 * k, y + (i * 0.2 + 0.055) * k, 0.06 * k, 0.06 * k, led, shape=MSO_SHAPE.OVAL)


def badge(s, x, y, label, fill=INK, color=WHITE, d=0.5):
    b = box(s, x, y, d, d, fill, shape=MSO_SHAPE.OVAL)
    text(s, x, y, d, d, label, 15, color, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    return b


# ---------------------------------------------------------------- native charts
def chart(s, x, y, w, h, cats, series, colors, kind=XL_CHART_TYPE.COLUMN_CLUSTERED, fmt="0", labels=False,
          legend=True, title=None, vmin=None, vmax=None, size=12):
    data = CategoryChartData()
    data.categories = cats
    for name, vals in series:
        data.add_series(name, [float(v) for v in vals])
    g = s.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), data)
    c = g.chart
    c.font.size = Pt(size); c.font.name = BODY; c.font.color.rgb = SLATE
    c.has_title = bool(title)
    if title:
        c.chart_title.text_frame.text = title
        r = c.chart_title.text_frame.paragraphs[0].runs[0].font
        r.size = Pt(14); r.name = HEAD; r.color.rgb = INK; r.bold = False
    c.has_legend = legend
    if legend:
        c.legend.position = XL_LEGEND_POSITION.TOP; c.legend.include_in_layout = False
    line = kind in (XL_CHART_TYPE.LINE, XL_CHART_TYPE.LINE_MARKERS)
    plot = c.plots[0]
    if not line:
        plot.gap_width = 60; plot.overlap = -5 if len(series) > 1 else 0
    for ser, col in zip(plot.series, colors):
        if line:
            ser.smooth = False
            ser.format.line.color.rgb = col; ser.format.line.width = Pt(2.25)
            if kind == XL_CHART_TYPE.LINE_MARKERS:
                ser.marker.style = 8; ser.marker.size = 8
                ser.marker.format.fill.solid(); ser.marker.format.fill.fore_color.rgb = col
                ser.marker.format.line.color.rgb = col
        else:
            ser.format.fill.solid(); ser.format.fill.fore_color.rgb = col
            ser.invert_if_negative = False
    if labels:
        plot.has_data_labels = True
        d = plot.data_labels
        d.number_format, d.number_format_is_linked = fmt, False
        d.position = XL_LABEL_POSITION.ABOVE if line else XL_LABEL_POSITION.OUTSIDE_END
        d.font.size = Pt(size - 1); d.font.color.rgb = INK
    va = c.value_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = LINE
    va.format.line.fill.background()
    va.tick_labels.number_format, va.tick_labels.number_format_is_linked = fmt, False
    if vmin is not None:
        va.minimum_scale = vmin
    if vmax is not None:
        va.maximum_scale = vmax
    c.category_axis.format.line.color.rgb = LINE
    c.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    return c


def table(s, x, y, w, h, rows, widths, size=13, head=INK, fills=None, bold_cells=()):
    t = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h)).table
    tp = t._tbl.tblPr
    tp.set("bandRow", "0"); tp.set("firstRow", "0")
    for i, cw in enumerate(widths):
        t.columns[i].width = Inches(cw)
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = t.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = head if r == 0 else (fills or {}).get((r, c), WHITE)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = cell.margin_right = Inches(0.12)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
            run = p.add_run(); run.text = val
            f = run.font; f.size = Pt(size); f.name = BODY
            f.color.rgb = WHITE if r == 0 else INK
            f.bold = r == 0 or (r, c) in bold_cells
    return t


def red_row(sc, base):
    return red[(red.scenario == sc) & (red.baseline == base) & (red.metric == "p95_ms")].iloc[0]


ontime = runs.groupby(["scenario", "policy"]).ontime.mean() * 100
ontime_all = runs.groupby("policy").ontime.mean() * 100
d3 = det[det.k == 3]
recall = d3.groupby(["kind", "magnitude"]).recall.mean()
recall_all = d3.groupby("magnitude").recall.mean()
fpr = d3[d3.magnitude == 0].fpr.mean() * 100
overhead = lambda n, p: ov[(ov.nodes == n) & (ov.policy == p)].overhead_ms.iloc[0]

# ================================================================ 1. title
s = new_slide(dark=True)
text(s, 0.8, 0.75, 6, 0.3, "CS-335 INTERNET OF THINGS  |  BESE-14-A", 13, AMBER, True)
text(s, 0.8, 1.35, 6.9, 2.4, "Catching Electricity Theft at the Fog Edge", 46, WHITE, font=HEAD)
text(s, 0.8, 3.85, 6.6, 0.9, "LAA-FNS: Latency-Aware Adaptive Fog Node Selection for IoT-based theft detection", 18, ICE)
text(s, 0.8, 5.05, 6, 0.3, "Team The NextStep  |  Instructor: Dr. Fatima Abdullah", 13, MUTED)
for i, (name, cms) in enumerate([("Huzaifa Hanif", "455664"), ("Muhammad Suleman Faisal", "470297"),
                                 ("Syed Muneeb Ur Rehman Bukhari", "465315"), ("Abdullah Yaseen Khan", "478207")]):
    text(s, 0.8, 5.48 + i * 0.34, 3.6, 0.3, name, 14, WHITE)
    text(s, 4.5, 5.48 + i * 0.34, 1.2, 0.3, cms, 14, MUTED)
# illustration: transformer feeding metered houses; one has an unmetered tap
card(s, 8.0, 0.75, 4.55, 6.0, NIGHT, None)
transformer(s, 9.75, 1.15, 1.0)
text(s, 8.0, 1.93, 4.55, 0.3, "Transformer meter", 12, ICE, align=PP_ALIGN.CENTER)
connector(s, 10.27, 2.3, 10.27, 2.75, ICE, 1.5, False)
connector(s, 8.75, 2.75, 11.8, 2.75, ICE, 1.5, False)
for i, x in enumerate([8.35, 9.87, 11.4]):
    thief = i == 2
    connector(s, x + 0.4, 2.75, x + 0.4, 3.2, CORAL if thief else ICE, 1.5, False)
    house(s, x, 3.2, 1.0, ICE, CORAL if thief else AMBER)
    meter(s, x + 0.15, 4.15, 1.0)
box(s, 11.95, 2.95, 0.3, 0.45, CORAL, shape=MSO_SHAPE.LIGHTNING_BOLT)
text(s, 11.0, 4.9, 1.45, 0.5, "Unmetered tap", 12, rgb("FF9C85"), True, PP_ALIGN.CENTER)
server(s, 9.95, 5.55, 1.0, AMBER, INK)
text(s, 8.0, 6.25, 4.55, 0.3, "Fog node checks the energy balance", 12, ICE, align=PP_ALIGN.CENTER)

# ================================================================ 2. the problem
s = new_slide("Where does the missing energy go?", "The problem")
card(s, 0.7, 1.65, 11.95, 4.4)
transformer(s, 1.45, 2.85, 1.5)
text(s, 1.0, 4.1, 2.5, 0.9, ["Energy supplied", "measured at the transformer"], 14, INK, align=PP_ALIGN.CENTER)
text(s, 3.55, 2.95, 0.6, 0.7, "−", 40, SLATE, align=PP_ALIGN.CENTER)
for i in range(3):
    house(s, 4.4 + i * 0.85, 2.55, 0.9)
    meter(s, 4.55 + i * 0.85, 3.35, 0.85)
text(s, 4.2, 4.1, 2.9, 0.9, ["Energy billed", "sum of household meters"], 14, INK, align=PP_ALIGN.CENTER)
text(s, 7.15, 2.95, 0.6, 0.7, "−", 40, SLATE, align=PP_ALIGN.CENTER)
for i in range(3):
    box(s, 7.95 + i * 0.42, 3.05 + i * 0.12, 0.3, 0.55 - i * 0.12, MUTED, shape=MSO_SHAPE.CAN)
text(s, 7.6, 4.1, 2.0, 0.9, ["Technical loss", "lines and heating"], 14, INK, align=PP_ALIGN.CENTER)
text(s, 9.6, 2.95, 0.6, 0.7, "=", 40, SLATE, align=PP_ALIGN.CENTER)
box(s, 10.55, 2.5, 1.45, 1.45, CORAL_SOFT, CORAL, MSO_SHAPE.OVAL, 2)
text(s, 10.55, 2.5, 1.45, 1.45, "?", 48, CORAL, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
text(s, 10.0, 4.1, 2.55, 0.9, ["Unaccounted", "a suspected imbalance"], 14, INK, align=PP_ALIGN.CENTER)
text(s, 1.0, 5.35, 11.3, 0.4, "A gap above the normal level triggers an inspection. It is not proof of theft.", 14, SLATE, align=PP_ALIGN.CENTER)
takeaway(s, "No labelled theft history is needed: the check compares physical measurements.")

# ================================================================ 3. why latency
s = new_slide("An alert is only useful if it arrives in time", "Motivation")
steps = [("Readings", "A window of meter data is ready"), ("Network", "Transmission, delay, jitter and loss"),
         ("Queue", "Waiting behind other requests"), ("Processing", "Depends on node speed and load"),
         ("Alert", "Result must beat its deadline")]
for i, (h, d) in enumerate(steps):
    x = 0.7 + i * 2.42
    last = i == 4
    card(s, x, 2.2, 2.1, 2.2, CORAL_SOFT if last else WHITE, CORAL if last else LINE)
    badge(s, x + 0.8, 1.95, str(i + 1), CORAL if last else INK)
    text(s, x + 0.1, 2.75, 1.9, 0.4, h, 19, INK, align=PP_ALIGN.CENTER, font=HEAD)
    text(s, x + 0.15, 3.3, 1.8, 0.9, d, 13, SLATE, align=PP_ALIGN.CENTER)
    if i < 4:
        connector(s, x + 2.14, 3.3, x + 2.38, 3.3, AMBER, 2.5)
box(s, 3.12, 4.65, 6.95, 0.28, AMBER, shape=MSO_SHAPE.LEFT_RIGHT_ARROW)
text(s, 3.12, 5.0, 6.95, 0.4, "These three change from node to node and from moment to moment", 14, SLATE, align=PP_ALIGN.CENTER)
takeaway(s, "So the choice of fog node is a design variable, not an afterthought.")

# ================================================================ 4. objectives
s = new_slide("What we set out to do", "Objectives")
goals = [("Detect", "Energy-balance check per distribution area with a threshold learned from theft-free days"),
         ("Schedule", "LAA-FNS: filter the eligible fog nodes, then rank them by latency, load, cost and pressure"),
         ("Evaluate", "Compare with Random, Nearest and Least-loaded in six scenarios, and check in Docker")]
for i, (h, d) in enumerate(goals):
    x = 0.7 + i * 4.07
    card(s, x, 1.75, 3.8, 4.2)
    if i == 0:
        meter(s, x + 0.45, 2.2, 1.35)
    elif i == 1:
        server(s, x + 0.45, 2.3, 1.2)
    else:
        for k, bh in enumerate([0.35, 0.6, 0.85]):
            box(s, x + 0.45 + k * 0.3, 3.05 - bh, 0.2, bh, AMBER if k == 2 else NIGHT)
    text(s, x + 0.45, 3.45, 3.0, 0.45, h, 24, INK, font=HEAD)
    text(s, x + 0.45, 4.1, 3.0, 1.6, d, 15, SLATE)
takeaway(s, "Software only: SimPy simulation plus a Docker emulation. No physical hardware.")

# ================================================================ 5. architecture
s = new_slide("System architecture", "Design")
card(s, 0.7, 1.6, 2.7, 4.45)
text(s, 0.7, 1.75, 2.7, 0.3, "10 distribution areas", 14, INK, True, PP_ALIGN.CENTER)
transformer(s, 1.65, 2.2, 0.8)
for r in range(2):
    for c in range(3):
        house(s, 0.98 + c * 0.77, 3.05 + r * 0.85, 0.78)
text(s, 0.8, 4.85, 2.5, 0.9, "About 100 households each, with meters and one transformer meter", 12, SLATE, align=PP_ALIGN.CENTER)
connector(s, 3.45, 3.7, 4.1, 3.7)
card(s, 4.15, 2.85, 1.75, 1.7)
box(s, 4.77, 3.05, 0.5, 0.42, INK, shape=MSO_SHAPE.CAN)
text(s, 4.15, 3.6, 1.75, 0.8, ["Gateway", "request"], 14, INK, align=PP_ALIGN.CENTER)
connector(s, 5.95, 3.7, 6.6, 3.7)
card(s, 6.65, 2.35, 2.45, 2.7, INK, None)
box(s, 7.67, 2.55, 0.4, 0.55, AMBER, shape=MSO_SHAPE.LIGHTNING_BOLT)
text(s, 6.65, 3.25, 2.45, 0.35, "LAA-FNS scheduler", 15, WHITE, True, PP_ALIGN.CENTER)
text(s, 6.65, 3.72, 2.45, 1.1, ["1. eligibility filter", "2. weighted score", "3. dispatch"], 13, ICE, align=PP_ALIGN.CENTER)
card(s, 10.2, 1.6, 2.45, 4.45)
text(s, 10.2, 1.75, 2.45, 0.3, "Fog layer: 10 nodes", 14, INK, True, PP_ALIGN.CENTER)
for i in range(10):
    server(s, 10.55 + (i % 2) * 1.1, 2.25 + (i // 2) * 0.68, 0.82)
text(s, 10.3, 5.6, 2.25, 0.3, "differ in CPU, delay, load", 11, SLATE, align=PP_ALIGN.CENTER)
connector(s, 9.15, 3.2, 10.15, 3.2)
connector(s, 10.15, 4.35, 9.15, 4.35, AMBER, 2, True, True)
text(s, 9.1, 2.88, 1.1, 0.25, "request", 11, SLATE, align=PP_ALIGN.CENTER)
text(s, 9.1, 4.5, 1.1, 0.5, "RTT, time, heartbeat", 10, SLATE, align=PP_ALIGN.CENTER)
takeaway(s, "A node runs the detection and flags a suspected imbalance when E_unaccounted exceeds the area threshold.")

# ================================================================ 6. detection method
s = new_slide("Detection by energy balance", "Method")
terms = [("E_unaccounted", "energy nobody is billed for", CORAL_SOFT, CORAL), ("E_transformer", "supplied to the area", WHITE, LINE),
         ("Σ E_meter", "reported by households", WHITE, LINE), ("E_loss", "estimated technical loss", WHITE, LINE)]
for i, (h, d, fc, lc) in enumerate(terms):
    x = 0.7 + i * 3.17
    card(s, x, 1.75, 2.45, 1.35, fc, lc)
    text(s, x, 2.0, 2.45, 0.4, h, 20, INK, align=PP_ALIGN.CENTER, font=HEAD)
    text(s, x, 2.52, 2.45, 0.3, d, 12, SLATE, align=PP_ALIGN.CENTER)
    if i < 3:
        text(s, x + 2.45, 2.02, 0.72, 0.6, "=" if i == 0 else "−", 30, SLATE, align=PP_ALIGN.CENTER)
info = [("Threshold", "θ = mean + 3 × standard deviation of 14 theft-free days, computed separately for every area"),
        ("Hidden load", "An unmetered tap draws energy the household meters never see"),
        ("Under-reporting", "A tampered meter reports less than the home really uses")]
for i, (h, d) in enumerate(info):
    y = 3.45 + i * 0.9
    badge(s, 0.7, y + 0.1, ["θ", "1", "2"][i], AMBER if i == 0 else INK, INK if i == 0 else WHITE)
    text(s, 1.45, y + 0.2, 2.5, 0.35, h, 17, INK, font=HEAD)
    text(s, 4.1, y + 0.22, 8.5, 0.35, d, 15, SLATE)
takeaway(s, "Window above θ: suspected imbalance. Inspection decides whether it is theft.")

# ================================================================ 7. energy balance chart
areas, t0 = make_dataset(3, 0.05, theft_kind="hidden")
detector = Detector(areas, t0)
area = next(a for a in areas if a.theft is not None)
start = area.theft.start - 96
idx = np.arange(start, start + 7 * 48, 3)
u = area.unaccounted[idx]
theta = float(detector.theta[area.area_id])
s = new_slide("The gap jumps when theft starts", "One simulated area, 5% hidden load")
card(s, 0.7, 1.6, 11.95, 4.5)
cats = [f"Day {int(i / 48 - t0 / 48) + 1}" for i in idx]
c = chart(s, 0.85, 1.7, 11.65, 4.3, cats, [("Unaccounted energy (kWh per 30 min)", u), ("Threshold θ", [theta] * len(idx))],
          [rgb("34436A"), CORAL], XL_CHART_TYPE.LINE, fmt="0.0")
ax = c.category_axis._element
for tag, val in (("c:tickLblSkip", "16"), ("c:tickMarkSkip", "16")):
    el = ax.find(qn(tag))
    if el is None:
        el = ax.makeelement(qn(tag), {}); ax.find(qn("c:noMultiLvlLbl")).addprevious(el)
    el.set("val", val)
takeaway(s, "Before the theft the gap stays near zero; afterwards it stays above the threshold.")

# ================================================================ 8. LAA-FNS
s = new_slide("LAA-FNS: how a node is chosen", "Scheduling heuristic")
badge(s, 0.7, 1.65, "1")
text(s, 1.35, 1.72, 11, 0.4, "Filter: drop nodes that cannot serve the request", 18, INK, font=HEAD)
for i, (h, d) in enumerate([("Capacity", "queue space left"), ("Connectivity", "heartbeat alive"),
                            ("Data access", "may read this area"), ("Authorization", "allowed if high priority")]):
    x = 0.7 + i * 3.0
    card(s, x, 2.35, 2.95 - 0.12, 0.95)
    text(s, x, 2.5, 2.83, 0.3, h, 16, INK, True, PP_ALIGN.CENTER)
    text(s, x, 2.86, 2.83, 0.3, d, 12, SLATE, align=PP_ALIGN.CENTER)
badge(s, 0.7, 3.6, "2")
text(s, 1.35, 3.67, 8, 0.4, "Score the rest (min-max normalised); the lowest score wins", 18, INK, font=HEAD)
x = 0.7
for name, wgt, fc, tc in [("Latency", 0.60, AMBER, INK), ("Workload", 0.20, rgb("34436A"), WHITE),
                          ("Comm. cost", 0.10, rgb("8C97AD"), WHITE), ("Resource", 0.10, rgb("C3CAD8"), INK)]:
    w = 11.95 * wgt
    box(s, x, 4.3, w - 0.05, 0.9, fc)
    text(s, x, 4.3, w - 0.05, 0.9, [name, f"{wgt:.2f}"], 14, tc, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, gap=0)
    x += w
badge(s, 0.7, 5.5, "3")
text(s, 1.35, 5.57, 11, 0.4, "Dispatch, measure, repeat for every request", 18, INK, font=HEAD)
takeaway(s, "Weights come from our Assignment 1 design and were not tuned. No eligible node: retry after 100 ms, up to 3 times.")

# ================================================================ 9. feedback loop
s = new_slide("The scheduler learns from what nodes actually do", "Adaptivity")
loop = [(5.2, 1.6, "Choose", "lowest score among eligible nodes"), (8.9, 3.3, "Dispatch", "send the window to that node"),
        (5.2, 5.0, "Measure", "round-trip and processing time"), (1.5, 3.3, "Update", "moving averages per node")]
for i, (x, y, h, d) in enumerate(loop):
    card(s, x, y, 2.9, 1.05, AMBER_SOFT if i == 3 else WHITE, AMBER if i == 3 else LINE)
    text(s, x, y + 0.14, 2.9, 0.4, h, 19, INK, align=PP_ALIGN.CENTER, font=HEAD)
    text(s, x, y + 0.62, 2.9, 0.3, d, 12, SLATE, align=PP_ALIGN.CENTER)
connector(s, 8.15, 2.15, 10.35, 3.25, AMBER, 2.5)
connector(s, 10.35, 4.4, 8.15, 5.5, AMBER, 2.5)
connector(s, 5.15, 5.5, 2.95, 4.4, AMBER, 2.5)
connector(s, 2.95, 3.25, 5.15, 2.15, AMBER, 2.5)
server(s, 6.15, 3.2, 1.65)
text(s, 4.55, 4.35, 4.2, 0.3, "Fog nodes", 13, SLATE, align=PP_ALIGN.CENTER)
text(s, 9.45, 1.65, 3.2, 1.2, "Old estimates fade back to a prior, so an unused node gets another chance", 13, SLATE)
text(s, 0.7, 1.65, 3.2, 1.2, "A node is suspected only after 2 timeouts, not after one slow reply", 13, SLATE)
takeaway(s, "Slow links and busy nodes show up in the measurements, so the ranking follows current conditions.")

# ================================================================ 10. baselines
s = new_slide("What LAA-FNS is compared against", "Baselines")
rows = [["Policy", "How it picks a node", "Link delay", "Node load", "Feedback"],
        ["Random", "Any eligible node", "no", "no", "no"],
        ["Nearest", "Lowest propagation delay", "yes", "no", "no"],
        ["Least-loaded", "Fewest tasks per core", "no", "yes", "heartbeat"],
        ["LAA-FNS", "Lowest weighted score", "yes (measured)", "yes", "RTT, time, heartbeat"]]
table(s, 0.7, 1.8, 11.95, 3.6, rows, [2.4, 3.7, 1.9, 1.5, 2.45], 16,
      fills={(4, c): AMBER_SOFT for c in range(5)}, bold_cells={(4, 0)})
takeaway(s, "All four use the same eligibility filter, so the comparison isolates the ranking rule.")

# ================================================================ 11. setup
s = new_slide("Experimental setup", "Evaluation")
for i, (n, d) in enumerate([("10 × 100", "areas × households, 30-min readings"), ("14 + 14", "calibration and test days, synthetic CER-style"),
                            ("10", "fog nodes with different cores, speed, delay, loss"), ("10", "runs per scenario and policy, 95% CI")]):
    x = 0.7 + i * 3.02
    card(s, x, 1.65, 2.8, 1.9)
    text(s, x, 1.85, 2.8, 0.7, n, 36, INK, align=PP_ALIGN.CENTER, font=HEAD)
    text(s, x + 0.2, 2.75, 2.4, 0.7, d, 13, SLATE, align=PP_ALIGN.CENTER)
desc = {"Low load": "25 requests per second", "High load": "110 requests per second", "Congested links": "links near the area slow down",
        "Node failure": "nodes drop out mid-run", "Mixed priority": "25% urgent, 250 ms deadline", "Similar nodes": "control: identical nodes"}
for i, (h, d) in enumerate(desc.items()):
    x, y = 0.7 + (i % 3) * 4.03, 3.85 + (i // 3) * 1.15
    card(s, x, y, 3.9, 1.0, NIGHT, None)
    text(s, x + 0.25, y + 0.16, 3.4, 0.35, h, 17, WHITE, font=HEAD)
    text(s, x + 0.25, y + 0.58, 3.4, 0.3, d, 13, ICE)
takeaway(s, "Weight sensitivity uses separate seeds; comparisons between policies use paired tests.")

# ================================================================ 12. p95 latency
p95 = runs.groupby(["scenario", "policy"]).p95_ms.mean()
s = new_slide("Tail latency by scenario", "Result: 95th-percentile latency (ms)")
card(s, 0.7, 1.6, 11.95, 4.5)
chart(s, 0.85, 1.7, 11.65, 4.3, SCEN, [(p, [p95[(sc, p)] for sc in SCEN]) for p in POL], [PCOL[p] for p in POL])
takeaway(s, "LAA-FNS has the lowest p95 in 5 of 6 scenarios. On identical nodes it is not the fastest.")

# ================================================================ 13. reduction table
s = new_slide("How much p95 latency LAA-FNS saves", "Result: reduction against each baseline")
bases = ["Random", "Nearest", "Least-loaded"]
rows = [["Scenario"] + [f"vs {b}" for b in bases]]
fills = {}
for r, sc in enumerate(SCEN, 1):
    row = [sc]
    for c, b in enumerate(bases, 1):
        v = red_row(sc, b).reduction_pct
        row.append(f"{v:+.1f}%")
        fills[(r, c)] = CORAL_SOFT if v < 0 else (rgb("F8CF7A") if v >= 50 else rgb("FBE3B0") if v >= 20 else AMBER_SOFT)
    rows.append(row)
table(s, 0.7, 1.7, 11.95, 4.3, rows, [3.55, 2.8, 2.8, 2.8], 17, fills=fills)
takeaway(s, "Positive means LAA-FNS is faster. Red cells are where it lost: the identical-node control.")

# ================================================================ 14. deadlines
s = new_slide("Answers that arrive before the deadline", "Result: timely completion (%)")
card(s, 0.7, 1.6, 8.7, 4.5)
chart(s, 0.8, 1.7, 8.5, 4.3, SCEN, [(p, [ontime[(sc, p)] for sc in SCEN]) for p in POL], [PCOL[p] for p in POL],
      vmin=0, vmax=100, size=11)
for i, p in enumerate(["LAA-FNS", "Nearest"]):
    y = 1.6 + i * 2.3
    card(s, 9.65, y, 3.0, 2.15, AMBER_SOFT if i == 0 else WHITE, AMBER if i == 0 else LINE)
    text(s, 9.65, y + 0.35, 3.0, 0.8, f"{ontime_all[p]:.1f}%", 44, INK, align=PP_ALIGN.CENTER, font=HEAD)
    text(s, 9.85, y + 1.35, 2.6, 0.6, f"{p}, average over all scenarios", 13, SLATE, align=PP_ALIGN.CENTER)
takeaway(s, "Lost and unfinished requests count as failures.")

# ================================================================ 15. detection result
mags = [0.01, 0.02, 0.05, 0.10, 0.20]
s = new_slide("Detection is reliable from 5% theft upward", "Result: recall")
card(s, 0.7, 1.6, 8.7, 4.5)
chart(s, 0.8, 1.7, 8.5, 4.3, [f"{m * 100:.0f}% stolen" for m in mags],
      [("Hidden load", [recall[("hidden", m)] for m in mags]), ("Meter under-reporting", [recall[("underreport", m)] for m in mags])],
      [rgb("34436A"), AMBER], labels=True, fmt="0.00", vmin=0, vmax=1.15)
for i, (v, d) in enumerate([(f"{recall_all[0.02]:.2f}", "recall at 2% theft: close to the noise floor"),
                            (f"{fpr:.1f}%", "false-positive rate on theft-free windows")]):
    y = 1.6 + i * 2.3
    card(s, 9.65, y, 3.0, 2.15)
    text(s, 9.65, y + 0.35, 3.0, 0.8, v, 44, INK, align=PP_ALIGN.CENTER, font=HEAD)
    text(s, 9.85, y + 1.35, 2.6, 0.6, d, 13, SLATE, align=PP_ALIGN.CENTER)
takeaway(s, "Single 30-minute window on synthetic data, so these figures describe our noise model.")

# ================================================================ 16. sensitivity
names = ["default (0.6,.2,.1,.1)", "latency only", "equal", "no latency term", "cost heavy", "load heavy"]
shown = ["default", "latency only", "equal", "no latency", "cost heavy", "load heavy"]
s = new_slide("Do the weights matter?", "Sensitivity: p95 latency (ms)")
for i, sc in enumerate(["High load", "Congested links"]):
    m = sens[sens.scenario == sc].groupby("weights").p95_ms.mean()
    x = 0.7 + i * 6.07
    card(s, x, 1.6, 5.88, 4.5)
    c = chart(s, x + 0.1, 1.7, 5.68, 4.3, shown, [("p95 (ms)", [m[n] for n in names])], [rgb("8C97AD")],
              labels=True, legend=False, title=sc, vmin=0)
    pt = c.plots[0].series[0].points[0]
    pt.format.fill.solid(); pt.format.fill.fore_color.rgb = AMBER
takeaway(s, "Ignoring latency hurts under congestion. Our default is reasonable but not the best setting.")

# ================================================================ 17. overhead
s = new_slide("What the smarter choice costs", "Scheduler overhead")
card(s, 0.7, 1.6, 8.7, 4.5)
nodes = sorted(ov.nodes.unique())
chart(s, 0.8, 1.7, 8.5, 4.3, [f"{n} nodes" for n in nodes], [(p, [overhead(n, p) for n in nodes]) for p in POL],
      [PCOL[p] for p in POL], fmt="0.0")
for i, n in enumerate([10, 1000]):
    y = 1.6 + i * 2.3
    card(s, 9.65, y, 3.0, 2.15)
    v = overhead(n, "LAA-FNS")
    text(s, 9.65, y + 0.35, 3.0, 0.8, f"{v:.3f} ms" if v < 1 else f"{v:.1f} ms", 34, INK, align=PP_ALIGN.CENTER, font=HEAD)
    text(s, 9.85, y + 1.35, 2.6, 0.6, f"per LAA-FNS decision with {n} nodes", 13, SLATE, align=PP_ALIGN.CENTER)
takeaway(s, "LAA-FNS costs the most per decision, but this is tiny next to request latency of about 100 ms.")

# ================================================================ 18. emulation stack
s = new_slide("Checking the logic on a live stack", "Docker emulation")
card(s, 0.7, 2.75, 2.5, 1.7, INK, None)
text(s, 0.7, 3.1, 2.5, 0.4, "Scheduler", 19, WHITE, align=PP_ALIGN.CENTER, font=HEAD)
text(s, 0.8, 3.65, 2.3, 0.6, "same selection code as the simulator", 12, ICE, align=PP_ALIGN.CENTER)
card(s, 4.0, 2.75, 1.8, 1.7, AMBER_SOFT, AMBER)
text(s, 4.0, 3.1, 1.8, 0.4, "MQTT", 19, INK, align=PP_ALIGN.CENTER, font=HEAD)
text(s, 4.0, 3.65, 1.8, 0.6, "Mosquitto broker", 12, SLATE, align=PP_ALIGN.CENTER)
connector(s, 3.25, 3.6, 3.95, 3.6)
for i, (spd, dl) in enumerate([("0.8", 4), ("1.0", 16), ("1.2", 30), ("1.5", 60), ("2.0", 100)]):
    y = 1.6 + i * 0.9
    card(s, 6.85, y, 2.8, 0.75)
    server(s, 7.0, y + 0.1, 0.9)
    text(s, 7.75, y + 0.07, 1.8, 0.3, f"Fog node {i + 1}", 14, INK, True)
    text(s, 7.75, y + 0.41, 1.85, 0.25, f"speed {spd}×, delay {dl} ms", 11, SLATE)
    connector(s, 5.85, 3.6, 6.8, y + 0.37, MUTED, 1.25)
for i, (h, d) in enumerate([("InfluxDB", "stores latency and alerts"), ("Grafana", "dashboard of each run")]):
    y = 2.0 + i * 1.95
    card(s, 10.45, y, 2.2, 1.25)
    text(s, 10.45, y + 0.2, 2.2, 0.4, h, 18, INK, align=PP_ALIGN.CENTER, font=HEAD)
    text(s, 10.5, y + 0.75, 2.1, 0.3, d, 11, SLATE, align=PP_ALIGN.CENTER)
connector(s, 11.55, 3.3, 11.55, 3.9)
connector(s, 1.95, 2.72, 1.95, 1.45, arrow=False)          # the scheduler writes to InfluxDB
connector(s, 1.95, 1.45, 11.55, 1.45, arrow=False)
connector(s, 11.55, 1.45, 11.55, 1.97)
takeaway(s, "tc-netem shapes each node's link and stress-ng adds background load. One 40 s run per policy.")

# ================================================================ 19. emulation result
s = new_slide("The emulation agrees only partly", "Emulation result")
s.shapes.add_picture(f"{F}/grafana_dashboard.png", Inches(0.7), Inches(1.6), height=Inches(4.5))
rows = [["Mean (ms)", "Simulated", "Emulated"]] + [[p, f"{emu.loc[p].sim_mean_ms:.0f}", f"{emu.loc[p].emu_mean_ms:.0f}"] for p in POL]
table(s, 8.55, 1.6, 4.1, 2.3, rows, [1.9, 1.1, 1.1], 13)
text(s, 8.55, 4.2, 4.1, 1.9, ["Node choices match the simulator for Random and Nearest.",
                              "They do not match for LAA-FNS or Least-loaded. Likely cause (untested): heartbeats report only busy or idle."], 14, SLATE, gap=10)
takeaway(s, "We report this as it is: the emulation did not clearly reproduce the simulated gains.")

# ================================================================ 20. limitations
s = new_slide("Honest limitations", "What this work does not show")
lim = [("Synthetic data", "The CER trial needs a data-use agreement, so load profiles are CER-style"),
       ("Simulated gains", "Node and link parameters are assumed; the emulation did not clearly reproduce them"),
       ("Scheduler simplifications", "Queue length is not averaged and there is no deadline filter"),
       ("Limited load", "High load uses about 12% of fleet capacity; runs last 120 s"),
       ("Small thefts", "A single-window check is weak below 2% of area energy"),
       ("Out of scope", "Task migration from Assignment 3 is not in the proposal")]
for i, (h, d) in enumerate(lim):
    x, y = 0.7 + (i % 2) * 6.07, 1.65 + (i // 2) * 1.5
    card(s, x, y, 5.88, 1.35)
    badge(s, x + 0.25, y + 0.42, str(i + 1))
    text(s, x + 1.0, y + 0.18, 4.65, 0.35, h, 17, INK, font=HEAD)
    text(s, x + 1.0, y + 0.6, 4.65, 0.65, d, 13, SLATE)
takeaway(s, "Next steps would be real meter data, saturation tests and a longer emulation.")

# ================================================================ 21. conclusion
s = new_slide("What we learned", "Conclusion", dark=True)
ll = [red_row(sc, "Least-loaded").reduction_pct for sc in HET]
for i, (v, h, d) in enumerate([
        (f"{min(ll):.0f}–{max(ll):.0f}%", "lower p95 latency", "than Least-loaded when nodes or links differ"),
        (f"{ontime_all['LAA-FNS']:.1f}%", "answered in time", "by LAA-FNS, averaged over all scenarios"),
        ("≥ 5%", "thefts found", "with recall of at least 0.99, without labelled history")]):
    x = 0.7 + i * 4.07
    card(s, x, 1.85, 3.8, 3.0, NIGHT, None)
    text(s, x, 2.25, 3.8, 0.9, v, 48, AMBER, align=PP_ALIGN.CENTER, font=HEAD)
    text(s, x, 3.35, 3.8, 0.4, h, 19, WHITE, align=PP_ALIGN.CENTER, font=HEAD)
    text(s, x + 0.35, 3.95, 3.1, 0.7, d, 14, ICE, align=PP_ALIGN.CENTER)
text(s, 0.7, 5.35, 11.95, 0.4, "On identical nodes LAA-FNS is slightly slower than Least-loaded and Random: it pays off only when nodes differ.", 16, ICE, align=PP_ALIGN.CENTER)
text(s, 0.7, 6.15, 11.95, 0.6, "Thank you. Questions?", 30, WHITE, align=PP_ALIGN.CENTER, font=HEAD)

prs.core_properties.title = "LAA-FNS Project Presentation"
prs.core_properties.author = prs.core_properties.last_modified_by = "Team The NextStep"
out = os.path.abspath(f"{ROOT}/../IoT_Project_Presentation_LAA-FNS.pptx")
prs.save(out)
print("wrote", out, len(prs.slides), "slides")
