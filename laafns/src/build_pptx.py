"""Build the presentation (16:9) from results and figures."""
import hugepage_fix  # noqa: F401
import os
import pandas as pd
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..")
F, R = f"{ROOT}/figures", f"{ROOT}/results"
red = pd.read_csv(f"{R}/reduction.csv"); runs = pd.read_csv(f"{R}/runs.csv"); det = pd.read_csv(f"{R}/detection.csv")
ov = pd.read_csv(f"{R}/overhead_scaling.csv")
NAVY, ACC, GREY = RGBColor(0x1f, 0x2d, 0x3d), RGBColor(0xe4, 0x57, 0x2e), RGBColor(0x55, 0x60, 0x6b)
prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def text(slide, x, y, w, h, paras, size=18, color=NAVY, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tf = tb.text_frame
    tf.word_wrap = True; tf.vertical_anchor = anchor
    for i, p in enumerate(paras if isinstance(paras, list) else [paras]):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align; para.space_after = Pt(6)
        segs = p if isinstance(p, list) else [(p, bold)]
        for t, b in segs:
            r = para.add_run(); r.text = t; r.font.size = Pt(size); r.font.bold = b; r.font.color.rgb = color; r.font.name = "Calibri"
    return tb


def slide(title, n):
    s = prs.slides.add_slide(BLANK)
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.25), Inches(7.5)); bar.fill.solid(); bar.fill.fore_color.rgb = ACC; bar.line.fill.background()
    text(s, 0.6, 0.35, 12.2, 0.9, title, 30, NAVY, True)
    text(s, 0.6, 7.0, 8, 0.4, "LAA-FNS | CS-335 IoT | Team The NextStep", 11, GREY)
    text(s, 12.0, 7.0, 1, 0.4, str(n), 11, GREY, align=PP_ALIGN.RIGHT)
    return s


def pic(s, name, x, y, maxw, maxh):
    w, h = Image.open(f"{F}/{name}").size
    sc = min(maxw / w, maxh / h)
    s.shapes.add_picture(f"{F}/{name}", Inches(x + (maxw - w * sc) / 2), Inches(y), Inches(w * sc), Inches(h * sc))


def bullets(s, items, x=0.6, y=1.5, w=12, h=5, size=20):
    text(s, x, y, w, h, [[("•  ", True), (t, False)] if isinstance(t, str) else [("•  ", True)] + t for t in items], size)


n = 1
s = prs.slides.add_slide(BLANK)
bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height); bg.fill.solid(); bg.fill.fore_color.rgb = NAVY; bg.line.fill.background()
text(s, 0.9, 1.8, 11.5, 2.2, "Latency-Aware Fog Framework for IoT-Based Electricity Theft Detection", 40, RGBColor(255, 255, 255), True)
text(s, 0.9, 4.2, 11.5, 0.6, "LAA-FNS: Latency-Aware Adaptive Fog Node Selection", 24, RGBColor(0xff, 0xb4, 0x9c))
text(s, 0.9, 5.2, 11.5, 1.4, ["Internet of Things (CS-335) | BESE-14-A | Dr. Fatima Abdullah",
                              "Team The NextStep: Huzaifa Hanif (455664), Muhammad Suleman Faisal (470297), Syed Muneeb Ur Rehman Bukhari (465315)"], 16, RGBColor(0xdd, 0xe3, 0xea))

n += 1; s = slide("Why latency matters for theft detection", n)
bullets(s, ["A theft alert is useful only if it arrives quickly; a discrepancy is a <b>suspected imbalance</b> to inspect, not proof of theft".replace("<b>", "").replace("</b>", ""),
            "Existing theft-detection work improves classifier accuracy; it does not treat response time or compute-node choice as a design variable",
            "Generic fog offloading ignores metering rules (data locality, authorization, fault tolerance)",
            [("Our idea: ", True), ("physical energy-balance check + LAA-FNS scheduling, validated in one software-only framework (no hardware)", False)]], size=22)

n += 1; s = slide("System architecture", n); pic(s, "architecture.png", 0.6, 1.5, 12.1, 4.2)
text(s, 0.6, 5.8, 12.1, 1.1, "10 areas × ~100 households · SimPy network (transmission, propagation, queuing, jitter, loss) · 10 heterogeneous fog nodes · Python scheduler service · Docker/MQTT/InfluxDB/Grafana emulation stack (written, not executed)", 16, GREY)

n += 1; s = slide("Detection: energy balance", n); pic(s, "energy_balance.png", 0.5, 1.4, 7.6, 5.4)
text(s, 8.3, 1.6, 4.7, 5, [[("E", True), ("unaccounted", False), (" = E", True), ("transformer", False), (" − Σ E", True), ("meter,i", False), (" − E", True), ("loss", False)],
                            "Threshold θ = mean + 3·sd on 14 theft-free days, per area",
                            "Theft types: hidden load (unmetered tap) and meter under-reporting",
                            "Needs no labeled theft history"], 18)

n += 1; s = slide("LAA-FNS: how a node is chosen", n)
bullets(s, [[("1. Eligibility filter: ", True), ("drop nodes without capacity, connectivity, data access or authorization", False)],
            [("2. Score ", True), ("(min-max normalised, lower is better): ", False), ("0.50·Latency + 0.25·Workload + 0.10·Comm. cost + 0.15·Resource pressure", True)],
            [("3. Feedback: ", True), ("moving averages of measured RTT and processing time; estimates fade to a prior; suspect a node only after 2 timeouts", False)],
            "Re-evaluated for every request; high-priority requests weight latency more",
            "Baselines: Random, Nearest, Least-loaded, all with the same eligibility filter"], size=20)

n += 1; s = slide("Experimental setup", n)
bullets(s, ["Data: 10 areas × 100 households, 30-min readings, 14 calibration + 14 test days (synthetic, CER-style)",
            "10 fog nodes: different cores, speed, link delay, loss, background load",
            "6 scenarios: low load · high load · congested links · node failure · mixed priority · similar nodes (control)",
            "10 runs per scenario and policy, mean ± 95% CI, paired t-tests; weight sensitivity on separate seeds",
            "Metrics: mean/p95 latency, % reduction, completion within deadline, precision/recall, scheduler overhead"], size=20)

n += 1; s = slide("Result: latency", n); pic(s, "latency.png", 0.5, 1.4, 12.3, 5.3)
def r(sc, b, m="p95_ms"): return red[(red.scenario == sc) & (red.baseline == b) & (red.metric == m)].iloc[0]
n += 1; s = slide("Result: p95 latency reduction by LAA-FNS", n); pic(s, "reduction.png", 0.4, 1.4, 7.4, 4.5)
lo = min(r(sc, "Least-loaded").reduction_pct for sc in runs.scenario.unique() if sc != "Similar nodes"); hi = max(r(sc, "Least-loaded").reduction_pct for sc in runs.scenario.unique() if sc != "Similar nodes")
text(s, 8.0, 1.5, 5.1, 5.3, [f"Heterogeneous scenarios: {lo:.0f}–{hi:.0f}% lower p95 than Least-loaded, up to {r('High load','Random').reduction_pct:.0f}% lower than Random",
                              f"Largest gain under congested links ({r('Congested links','Least-loaded').reduction_pct:.0f}% vs Least-loaded): measured RTT reveals slow links",
                              f"Similar nodes: ≈ no gain ({r('Similar nodes','Random').reduction_pct:.1f}% vs Random, {r('Similar nodes','Least-loaded').reduction_pct:.1f}% vs Least-loaded) — as expected",
                              "Nearest looks bad because nearby nodes are weak in our fleet"], 16)

n += 1; s = slide("Result: timely completion", n); pic(s, "completion.png", 0.5, 1.4, 7.6, 4.8)
text(s, 8.3, 1.6, 4.7, 5, ["≈99% of requests complete under every policy",
                            "Policies differ in answers arriving within the deadline: Nearest misses it for 19–37% of requests",
                            f"Timely recall of 5% theft: Nearest {runs[runs.policy=='Nearest'].recall_timely.mean():.2f}, LAA-FNS {runs[runs.policy=='LAA-FNS'].recall_timely.mean():.2f}"], 17)

n += 1; s = slide("Result: detection precision and recall", n); pic(s, "detection.png", 0.4, 1.4, 8.2, 3.9)
d3 = det[det.k == 3]
text(s, 8.8, 1.5, 4.3, 5.3, [f"Recall ≥ 0.99 for theft ≥ 5% of area energy", f"≈{d3[(d3.kind=='hidden')&(d3.magnitude==0.02)].recall.mean():.2f} at 2%, ≈{d3[(d3.kind=='hidden')&(d3.magnitude==0.01)].recall.mean():.2f} at 1%: below the noise floor",
                              f"False-positive rate {d3[d3.magnitude==0].fpr.mean()*100:.1f}% (loss-model error grows with load)", "Hidden load and under-reporting look alike to the energy balance"], 16)
text(s, 0.6, 5.5, 8, 1, "Single 30-minute window, θ = mean + 3 sd, 10 runs, 95% CI", 14, GREY)

n += 1; s = slide("Sensitivity and scheduler overhead", n); pic(s, "sensitivity.png", 0.3, 1.4, 7.4, 3.0); pic(s, "overhead.png", 8.0, 1.4, 5.0, 3.2)
o = lambda k, p: ov[(ov.nodes == k) & (ov.policy == p)].overhead_ms.iloc[0]
text(s, 0.6, 4.9, 12.2, 2, ["Ignoring latency or weighting cost heavily is clearly worse; equal weights beat the default under high load but not under congestion (defaults were fixed in advance, not tuned)",
                            f"Overhead: {o(10,'LAA-FNS'):.3f} ms/decision at 10 nodes ({o(10,'Least-loaded'):.3f} ms for Least-loaded), {o(1000,'LAA-FNS'):.1f} ms at 1000 nodes — negligible vs ≈100 ms latency"], 16)

n += 1; s = slide("Honest limitations", n)
bullets(s, ["Synthetic CER-style data (the CER trial needs a data-use agreement); detection numbers describe our noise model",
            "Latency results are simulated with assumed node and link parameters; the pattern (gain with heterogeneity) is the robust finding",
            "Docker/MQTT/Grafana emulation is written but was not executed (no Docker Compose on the dev machine): equivalence with the simulator is unverified",
            "'High load' uses only ~12% of total fleet capacity (weak nearby nodes saturate); full saturation not studied",
            "Single-window detection is weak below 2% theft"], size=19)

n += 1; s = slide("Conclusion", n)
bullets(s, ["Latency- and eligibility-aware node selection cuts tail latency when fog nodes differ in load or link delay, and gives no real gain when they are similar",
            "Timely completion stays near 99%; scheduling costs under 0.1 ms per decision at 10 nodes",
            "Energy balance finds thefts ≥ 5% without labeled history; larger imbalances are treated as suspected cases for inspection",
            "Everything is reproducible: code, results CSVs, figures, report and slides regenerate from scripts"], size=21)
out = f"{ROOT}/../IoT_Project_Presentation_LAA-FNS.pptx"; prs.save(out); print("wrote", os.path.abspath(out), len(prs.slides), "slides")
