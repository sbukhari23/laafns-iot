"""Build the project report PDF from results/, figures/ and the source code."""
import hugepage_fix  # noqa: F401
import json, os
import numpy as np, pandas as pd
from scipy import stats
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage, Table, TableStyle, PageBreak, KeepTogether

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
R, F = f"{ROOT}/results", f"{ROOT}/figures"
OUTPDF = f"{ROOT}/../IoT_Project_Report_LAA-FNS.pdf"

ss = getSampleStyleSheet()
B = ParagraphStyle("B", parent=ss["BodyText"], fontName="Helvetica", fontSize=10, leading=13.5, spaceAfter=6, alignment=4)
H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontName="Helvetica-Bold", fontSize=15, spaceBefore=12, spaceAfter=6, textColor=colors.HexColor("#1f2d3d"))
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=11.5, spaceBefore=8, spaceAfter=4, textColor=colors.HexColor("#1f2d3d"))
CAP = ParagraphStyle("CAP", parent=B, fontSize=8.5, leading=11, textColor=colors.HexColor("#444"), alignment=0)
TIT = ParagraphStyle("TIT", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=21, leading=25)
SUB = ParagraphStyle("SUB", parent=B, alignment=1, fontSize=10, textColor=colors.HexColor("#444"))
BUL = ParagraphStyle("BUL", parent=B, leftIndent=14, bulletIndent=3, spaceAfter=3, alignment=0)

W = A4[0] - 4 * cm


def img(path, width=W, caption=None):
    w, h = Image.open(path).size
    width = min(width, W)
    items = [RLImage(path, width=width, height=width * h / w)]
    if caption:
        items.append(Paragraph(caption, CAP))
    items.append(Spacer(1, 6))
    return KeepTogether(items)


def P(t): return Paragraph(t, B)
def bullets(xs): return [Paragraph(x, BUL, bulletText="•") for x in xs]


def table(rows, widths=None, head=True, fs=8):
    t = Table(rows, colWidths=widths, repeatRows=1 if head else 0)
    st = [("FONTSIZE", (0, 0), (-1, -1), fs), ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
          ("GRID", (0, 0), (-1, -1), .3, colors.HexColor("#bbb")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]
    if head:
        st += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8edf3")), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]
    t.setStyle(TableStyle(st))
    return t


def ci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    return stats.t.ppf(.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))


runs = pd.read_csv(f"{R}/runs.csv"); red = pd.read_csv(f"{R}/reduction.csv"); det = pd.read_csv(f"{R}/detection.csv")
ov = pd.read_csv(f"{R}/overhead_scaling.csv"); sens = pd.read_csv(f"{R}/sensitivity.csv")
scen = list(dict.fromkeys(runs.scenario)); POL = ["Random", "Nearest", "Least-loaded", "LAA-FNS"]


def rv(sc, base, metric="p95_ms"):
    return red[(red.scenario == sc) & (red.baseline == base) & (red.metric == metric)].iloc[0]


HET = [s for s in scen if s != "Similar nodes"]
het = lambda base: [rv(s, base).reduction_pct for s in HET]
assert all(v > 0 for b in POL[:3] for v in het(b)), "text says LAA-FNS has the lowest p95 in every heterogeneous scenario"
sim_ll, sim_rnd = rv("Similar nodes", "Least-loaded"), rv("Similar nodes", "Random")
assert sim_ll.reduction_pct < 0 and sim_rnd.reduction_pct < 0, "text says LAA-FNS is slower on similar nodes"
mg = runs.groupby(["scenario", "policy"])[["ontime", "completion", "mean_ms", "p95_ms"]].mean()
miss = lambda pol: [(1 - mg.loc[(s, pol)].ontime) * 100 for s in HET]
laa_means = [mg.loc[(s, "LAA-FNS")].mean_ms for s in HET]
laa_ontime = [mg.loc[(s, "LAA-FNS")].ontime * 100 for s in scen]
n_rejected = int(round((runs.rejected * runs.n).sum()))
emu = pd.read_csv(f"{R}/emulation_vs_sim.csv").set_index("policy")


def pm(g, metric, scale=1.0, nd=1):
    return f"{g[metric].mean() * scale:.{nd}f} ± {ci(g[metric]) * scale:.{nd}f}"


S = []
S += [Spacer(1, 20), Paragraph("Latency-Aware Fog Framework for IoT-Based Electricity Theft Detection", TIT),
      Paragraph("Final Project Report | Internet of Things (CS-335) | BESE-14-A | Instructor: Dr. Fatima Abdullah", SUB),
      Paragraph("Team The NextStep: Huzaifa Hanif (455664), Muhammad Suleman Faisal (470297), Syed Muneeb Ur Rehman Bukhari (465315)", SUB),
      Spacer(1, 10)]

S += [Paragraph("Abstract", H1),
      P("A theft alert is only useful if it arrives quickly. We built a software-only IoT simulation and emulation framework that "
        "detects electricity theft by comparing the energy measured at a distribution transformer with the sum of registered household "
        "meter readings, and that routes every detection request to a fog node using <b>LAA-FNS</b> (Latency-Aware Adaptive Fog Node Selection). "
        "LAA-FNS filters out ineligible nodes (capacity, connectivity, data access, authorization) and ranks the rest by a min-max normalised "
        "weighted score of estimated latency, workload, communication cost and resource pressure. We evaluate it in a SimPy discrete-event model "
        "of 10 distribution areas and 10 heterogeneous fog nodes against Random, Nearest-node and Least-loaded selection in six scenarios, with "
        "10 runs each and 95% confidence intervals. In the five heterogeneous scenarios LAA-FNS lowered p95 latency by "
        f"{min(het('Least-loaded')):.0f}–{max(het('Least-loaded')):.0f}% against Least-loaded and {min(het('Random')):.0f}–{max(het('Random')):.0f}% against Random. "
        f"When the nodes are identical it does not help: it was {abs(sim_ll.reduction_pct):.1f}% slower than Least-loaded and {abs(sim_rnd.reduction_pct):.1f}% slower than Random. "
        "The energy-balance detector reaches recall ≈ 1.0 for theft of 5% of area energy or more, and is weak below 2%. "
        "A small Docker emulation agreed with the simulator on the node choices of Random and Nearest, but not of LAA-FNS or Least-loaded. "
        "A discrepancy is treated as a <i>suspected imbalance</i> for inspection, not as proof of theft.")]

S += [Paragraph("1. Introduction and Goal", H1),
      P("Theft-detection research mostly improves classifier accuracy on consumption data. It rarely treats response time or the choice of "
        "compute node as design variables, while generic fog-offloading work handles arbitrary tasks without metering-specific rules. "
        "This project implements and tests the Assignment 1 design without hardware. The contributions are: (1) a physical energy-balance "
        "detector that needs no labeled theft history; (2) the LAA-FNS scheduler with eligibility rules and per-request re-evaluation; "
        "(3) a SimPy model of the network and fog layer; (4) a small Docker emulation of five fog nodes (Section 5); and (5) a reproducible evaluation with confidence intervals.")]

S += [Paragraph("2. System Design", H1), img(f"{F}/architecture.png", caption="Figure 1. Architecture: meters → gateway → LAA-FNS → fog nodes → threshold check."),
      Paragraph("2.1 Data and theft model", H2),
      P("Ten distribution areas of 100 households each produce 30-minute energy readings for 28 days; the first 14 days are theft-free and "
        "used to calibrate the threshold, the last 14 days are the test period. The transformer meter reports the true area energy plus technical "
        "losses (modelled as α·E², an I²R-like law, ≈4% at mean load, with random fluctuation). The detector estimates losses with a 5% model error, "
        "so it is not given perfect information. Two theft types are injected, both labeled per window: <b>hidden load</b> (energy drawn by an unmetered tap, "
        "seen only at the transformer) and <b>meter under-reporting</b> (tampered household meters report only part of their true energy). Magnitudes are "
        "1, 2, 5, 10 and 20% of area energy, active for 40% of the test period."),
      Paragraph("2.2 Energy-balance detection", H2),
      P("For each window the fog node computes E<sub>unaccounted</sub> = E<sub>transformer</sub> − Σ<sub>i</sub> E<sub>meter,i</sub> − E<sub>loss</sub>. "
        "An event is raised when it exceeds θ = mean + 3·sd of E<sub>unaccounted</sub> on the theft-free calibration days (per area)."),
      img(f"{F}/code/detection.png", 0.8 * W, "Listing 1. detection.py: threshold calibration and the stateless detector."),
      img(f"{F}/code/theft_injection.png", 0.95 * W, "Listing 2. data.py: transformer/meter series and theft injection (hidden load and under-reporting)."),
      img(f"{F}/energy_balance.png", 0.85 * W, "Figure 2. One area during a 5% hidden-load theft: E_unaccounted jumps above θ when theft starts."),
      Paragraph("2.3 Network and fog layer (SimPy)", H2),
      P("Gateways send requests over links with transmission time (size/bandwidth), propagation delay, exponential jitter and random loss. "
        "Each of the ten fog nodes has its own CPU cores and speed, a priority queue (high-priority requests first), link delay and loss, a limited queue, "
        "and a slowly varying background load from other tenants. Nodes send heartbeats with their utilisation every second. A request is answered "
        "or it times out after 2 s; the deadline is 500 ms (250 ms for high priority). Requests lost, rejected or still pending at the end count as failures.")]
S += [img(f"{F}/code/serve.png", 0.95 * W, "Listing 3. fognet.py: request handling, timeout and the node-side service process."),
      Paragraph("2.4 LAA-FNS scheduler", H2),
      P("<b>Step 1, eligibility.</b> A node is removed if it lacks data access to the request's area, is not authorized for high-priority (sensitive) requests, "
        "has missed heartbeats or timed out repeatedly (connectivity), or has no queue space (capacity). "
        "<b>Step 2, score.</b> The remaining nodes are ranked by score = 0.60·L + 0.20·W + 0.10·C + 0.10·R, where each term is min-max normalised "
        "over the eligible set (weights from the Assignment 1 design; one set for all requests): L is the estimated latency (moving average of measured round-trip transport time plus processing time, and queueing if all cores are busy), "
        "W the outstanding requests per core, C the communication cost, and R the utilisation reported by the heartbeat. "
        "If no node is eligible, the request waits 100 ms and is tried again, up to three times; it is then recorded as <i>rejected</i>. The waiting time counts as latency. "
        "<b>Step 3, feedback.</b> Each response updates exponential moving averages (α=0.3). Measurements fade back to the static prior with a 15 s time "
        "constant so that a node that was slow earlier is re-tested, and a node is suspected only after two consecutive timeouts, because a single timeout may be packet loss."),
      img(f"{F}/code/eligibility.png", 0.9 * W, "Listing 4. scheduler.py: eligibility filter (shared by all four policies)."),
      img(f"{F}/code/laafns_score.png", 0.95 * W, "Listing 5. scheduler.py: the LAA-FNS score and selection."),
      img(f"{F}/code/feedback.png", 0.9 * W, "Listing 6. scheduler.py: measurement feedback, probation after repeated timeouts."),
      P("<b>Baselines.</b> Random picks uniformly among eligible nodes; Nearest picks the lowest configured propagation delay; Least-loaded picks the lowest "
        "outstanding/cores + reported utilisation. All three use the same eligibility filter, so the comparison isolates the ranking rule.")]

fleet = [["Node profile", "Cores", "Speed", "One-way prop. delay", "Bandwidth", "Cost", "Bg load"]]
from scenarios import heterogeneous_fleet  # noqa: E402
cores = [1, 1, 2, 2, 2, 2, 4, 4, 4, 8]; speed = [0.8, 1.0, 1.0, 1.2, 1.0, 1.5, 1.0, 1.2, 1.5, 2.0]
prop = [2, 3, 4, 6, 8, 12, 18, 25, 35, 50]; bw = [12, 12, 10, 10, 8, 8, 6, 5, 5, 4]; cost = [1, 1, 1.5, 1.5, 2, 2, 3, 3, 4, 5]; bg = [.45, .35, .2, .3, .1, .25, .15, .05, .1, .05]
for i in range(10):
    fleet.append([f"P{i+1}", cores[i], speed[i], f"{prop[i]} ms", f"{bw[i]} MB/s", cost[i], f"{bg[i]:.2f}"])

S += [Paragraph("3. Experimental Setup", H1),
      P("The heterogeneous fleet has nearby nodes that are weak and busy, and distant nodes that are strong and idle, which is the usual edge-versus-cloud trade-off. "
        "Profiles are randomly assigned to node indices for each run, and each node sees 6–9 of the 10 areas (every area is served by at least 3 authorized nodes). "
        "Processing work is 40 ms on a speed-1.0 CPU; one request carries 4 kB. Each run simulates 120 s of Poisson arrivals followed by a 5 s drain."),
      table(fleet, [2.6 * cm, 1.4 * cm, 1.4 * cm, 3.4 * cm, 2.4 * cm, 1.4 * cm, 1.8 * cm]), Spacer(1, 6)]
sc_rows = [["Scenario", "Rate", "Event", "Fleet"],
           ["Low load", "25 req/s", "none", "heterogeneous"], ["High load", "110 req/s", "none (4.4× the Low-load rate; ≈12% of aggregate fleet capacity, but individual weak nodes saturate)", "heterogeneous"],
           ["Congested links", "60 req/s", "+120 ms delay, +5% loss on 5 nearest nodes, 30–70% of run", "heterogeneous"],
           ["Node failure", "60 req/s", "3 of the stronger nodes (propagation-delay ranks 6, 7 and 9 of 10) down 30–70% of run", "heterogeneous"],
           ["Mixed priority", "70 req/s", "25% high-priority (authorized nodes only, 250 ms deadline)", "heterogeneous"],
           ["Similar nodes", "60 req/s", "none (control)", "10 identical nodes"]]
CELL = ParagraphStyle("CELL", parent=B, fontSize=8, leading=10, alignment=0, spaceAfter=0)
sc_rows = [[Paragraph(str(c), CELL) for c in r] for r in sc_rows]
S += [table(sc_rows, [3 * cm, 2.1 * cm, 8.4 * cm, 3 * cm]), Spacer(1, 6),
      P("Each scenario × policy uses the same 10 seeds (seed controls dataset, fleet assignment and arrivals, so policies see identical conditions). We report the mean with a "
        "95% Student-t confidence interval over the 10 runs, and paired t-tests for latency reduction. Weight sensitivity uses 10 <i>different</i> seeds so that no weights are tuned on the evaluation seeds. "
        "The default weights are those of the Assignment 1 design and were not tuned on the results.")]

# results
S += [Paragraph("4. Results", H1), Paragraph("4.1 Latency", H2), img(f"{F}/latency.png", caption="Figure 3. Average and 95th-percentile end-to-end latency (mean ± 95% CI, 10 runs).")]
rows = [["Scenario", "Policy", "Mean (ms)", "p95 (ms)", "Completed (%)", "In deadline (%)"]]
for sc in scen:
    for p in POL:
        g = runs[(runs.scenario == sc) & (runs.policy == p)]
        rows.append([sc if p == POL[0] else "", p, pm(g, "mean_ms"), pm(g, "p95_ms"), pm(g, "completion", 100), pm(g, "ontime", 100)])
S += [table(rows, [3 * cm, 2.6 * cm, 2.8 * cm, 2.8 * cm, 2.9 * cm, 2.9 * cm], fs=7.5), Paragraph("Table 1. Full results (mean ± 95% CI). 'Completed' counts only responses received; lost and pending requests are failures.", CAP), Spacer(1, 6)]
S += [Paragraph("4.2 Latency reduction", H2), img(f"{F}/reduction.png", 0.85 * W, "Figure 4. Percentage reduction of p95 latency achieved by LAA-FNS, paired by seed, with 95% CI.")]
rr = [["Scenario", "vs Random", "vs Nearest", "vs Least-loaded"]]
for sc in scen:
    row = [sc]
    for b in ("Random", "Nearest", "Least-loaded"):
        m = red[(red.scenario == sc) & (red.baseline == b) & (red.metric == "mean_ms")].iloc[0]
        p = red[(red.scenario == sc) & (red.baseline == b) & (red.metric == "p95_ms")].iloc[0]
        row.append(f"mean {m.reduction_pct:.1f}% | p95 {p.reduction_pct:.1f} ± {p.ci95:.1f}%")
    rr.append(row)
S += [table(rr, [3.2 * cm, 4.6 * cm, 4.6 * cm, 4.6 * cm], fs=7.5), Paragraph("Table 2. LAA-FNS latency reduction (positive = LAA-FNS faster).", CAP), Spacer(1, 6)]
S += bullets([
    "<b>Heterogeneous fleets:</b> LAA-FNS has the lowest mean p95 in every heterogeneous scenario. The gain over Least-loaded is largest under congested links "
    f"({rv('Congested links', 'Least-loaded').reduction_pct:.0f}%). This fits the design: LAA-FNS measures round-trip time and can see that links became slow, "
    "while Least-loaded sees only outstanding requests and utilisation.",
    f"<b>Similar nodes (control):</b> LAA-FNS is <i>slower</i>, by {abs(sim_ll.reduction_pct):.1f}% against Least-loaded and {abs(sim_rnd.reduction_pct):.1f}% against Random at p95 "
    f"(p = {sim_ll.p_value:.1g} and {sim_rnd.p_value:.1g}). The proposal expected little gain here; what we measured is a small loss. We have not tested its cause.",
    "<b>Nearest-node is poor here by construction:</b> in the heterogeneous fleet the nearby nodes are the weak, busy ones, and on identical nodes all delays tie, so it keeps "
    "choosing the first eligible node in the list. The large reductions against Nearest should not be over-interpreted."])
S += [img(f"{F}/completion.png", 0.85 * W, "Figure 5. Share of requests answered within their deadline."),
      P(f"Completion (a response received) is {runs.groupby(['scenario', 'policy']).completion.mean().min()*100:.0f}–{runs.groupby(['scenario', 'policy']).completion.mean().max()*100:.0f}% "
        "for every policy and scenario; the policies differ mainly in whether answers arrive <i>in time</i>. "
        f"In the heterogeneous scenarios Nearest misses the deadline for {min(miss('Nearest')):.0f}–{max(miss('Nearest')):.0f}% of requests and Random for up to {max(miss('Random')):.1f}%; "
        f"LAA-FNS answers {min(laa_ontime):.1f}–{max(laa_ontime):.1f}% in time in all six scenarios. "
        + (f"No request was rejected in any run, so these results show no effect of the retry rule. " if n_rejected == 0 else f"{n_rejected} requests were rejected. ")
        + "In the node-failure scenario requests in flight on a failing node are lost, and requests can still be sent to it until its heartbeats time out.")]

dd = det[det.k == 3].copy(); dd["kind2"] = dd.kind
S += [Paragraph("4.3 Detection precision and recall", H2), img(f"{F}/detection.png", caption="Figure 6. Precision and recall versus theft magnitude (pooled windows over 10 areas, 10 runs).")]
drow = [["Stolen energy", "Recall (hidden)", "Recall (under-reporting)", "Precision (hidden)", "Precision (under-rep.)"]]
for m in (0.01, 0.02, 0.05, 0.10, 0.20):
    h = dd[(dd.kind == "hidden") & (dd.magnitude == m)]; u = dd[(dd.kind == "underreport") & (dd.magnitude == m)]
    drow.append([f"{m*100:.0f}%", pm(h, "recall", 1, 3), pm(u, "recall", 1, 3), pm(h, "precision", 1, 3), pm(u, "precision", 1, 3)])
fpr0 = dd[dd.magnitude == 0].fpr
kk = det[(det.kind == "hidden") & (det.magnitude == 0.02)]
S += [table(drow, [2.6 * cm, 3.4 * cm, 3.8 * cm, 3.4 * cm, 3.6 * cm], fs=7.5), Paragraph("Table 3. Detection quality, θ = mean + 3 sd.", CAP), Spacer(1, 6)]
S += bullets([f"Theft of ≥ 5% of area energy is found almost always (recall ≥ 0.99); at 2% recall is about {dd[(dd.kind=='hidden')&(dd.magnitude==0.02)].recall.mean():.2f} and at 1% about {dd[(dd.kind=='hidden')&(dd.magnitude==0.01)].recall.mean():.2f}: "
              "the signal is below the noise floor set by loss-model error and meter error, so small thefts cannot be found with a single 30-minute window.",
              f"On theft-free windows the false-positive rate is {fpr0.mean()*100:.1f}%, higher than the 0.13% a Gaussian assumption would give, because the loss-estimation error grows with load and so the "
              "residual is not stationary. Precision therefore saturates near 0.98 instead of 1.0 (40% of windows are theft windows).",
              "Hidden load and under-reporting give almost identical curves because the energy balance sees only the unaccounted energy, not its cause. "
              "Under-reporting by <i>fewer</i> households than needed cannot reach large magnitudes, so we scale the number of tampered meters with the magnitude."]) 
# end-to-end effect
e2e = runs.groupby("policy")[["recall", "recall_timely"]].mean()
S += [P(f"<b>End-to-end effect.</b> In the scenario runs, recall is measured on requests rather than windows, so lost requests give no alert. Recall for 5% theft stays at "
        f"{runs.recall.min():.3f}–{runs.recall.max():.3f}. When the alert must also arrive before its deadline ('timely recall'), Nearest falls to "
        f"{runs[runs.policy=='Nearest'].recall_timely.mean():.2f} on average while LAA-FNS keeps {runs[runs.policy=='LAA-FNS'].recall_timely.mean():.3f}: slow routing makes alerts late, not wrong.")]

S += [Paragraph("4.4 Sensitivity to score weights", H2), img(f"{F}/sensitivity.png", 0.9 * W, "Figure 7. p95 latency for several weight settings (10 seeds not used in the main evaluation).")]
sh = sens[sens.scenario == "High load"].groupby("weights").p95_ms.mean(); sc_ = sens[sens.scenario == "Congested links"].groupby("weights").p95_ms.mean()
DFLT = "default (0.6,.2,.1,.1)"
assert sh["equal"] < sh[DFLT] and sc_["w_lat=0.75"] < sc_[DFLT], "sensitivity text no longer matches the CSV"
S += [P("Results are sensitive to the weights, more so under congestion. There, removing the latency term is clearly worse "
        f"({sc_['no latency term']:.0f} ms vs {sc_[DFLT]:.0f} ms p95), as are equal weights ({sc_['equal']:.0f} ms), load-heavy ({sc_['load heavy']:.0f} ms) and cost-heavy "
        f"({sc_['cost heavy']:.0f} ms) settings. The default is not the best setting in either scenario: under high load equal weights give a lower p95 "
        f"({sh['equal']:.0f} vs {sh[DFLT]:.0f} ms), and under congestion w<sub>lat</sub> = 0.75 is slightly lower ({sc_['w_lat=0.75']:.0f} vs {sc_[DFLT]:.0f} ms). "
        "The default weights are those of the Assignment 1 design and were not tuned on these results.")]
S += [Paragraph("4.5 Scheduler overhead", H2), img(f"{F}/overhead.png", 0.55 * W, "Figure 8. Decision time versus number of candidate nodes (single-threaded Python).")]
o10 = ov[(ov.nodes == 10) & (ov.policy == "LAA-FNS")].overhead_ms.iloc[0]; o1k = ov[(ov.nodes == 1000) & (ov.policy == "LAA-FNS")].overhead_ms.iloc[0]
o10b = ov[(ov.nodes == 10) & (ov.policy == "Least-loaded")].overhead_ms.iloc[0]
S += [P(f"With 10 nodes LAA-FNS takes {o10:.3f} ms per decision (Least-loaded {o10b:.3f} ms), grows roughly linearly, and reaches {o1k:.1f} ms at 1000 nodes. "
        f"This is far below the mean request latency of LAA-FNS ({min(laa_means):.0f}–{max(laa_means):.0f} ms in the heterogeneous scenarios). "
        "These are wall-clock timings and vary with the machine and its load.")]

S += [Paragraph("5. Emulation Check (Docker)", H1),
      P("The <font face='Courier'>emulation/</font> folder holds a Docker Compose setup: Mosquitto broker, five fog-node containers with CPU quotas, "
        "<font face='Courier'>tc netem</font> delay/jitter/loss on each node's interface and <font face='Courier'>stress-ng</font> background load, a scheduler service that runs the <i>same</i> "
        "Python policy classes as the simulator, and InfluxDB + Grafana. The scheduler writes latency, alert (<i>suspected imbalance</i>) and inspection outcome "
        "(<i>confirmed theft</i> or <i>false alarm</i>) measurements, and a provisioned Grafana dashboard shows them separately. "
        "<font face='Courier'>compare_emulation_sim.py</font> compares per-node request shares and latency against the SimPy model of the same five-node fleet."),
      img(f"{F}/code/compose.png", 0.95 * W, "Listing 7. docker-compose.yml: fog-node definitions (CPU quota, speed, netem delay, background load)."),
      img(f"{F}/code/entrypoint.png", 0.95 * W, "Listing 8. entrypoint.sh: tc-netem and stress-ng set-up inside each container."),
      P("We ran the stack once per policy (Docker in WSL, 10 requests/s for 40 s, about 400 requests each) and compared it with the simulator "
        "of the same five-node fleet (mean of 10 seeds). Node 1 is the nearest and slowest, node 5 the farthest and fastest.")]
share = lambda s: " / ".join(f"{v*100:.0f}" for v in json.loads(s))
erows = [["Policy", "Share of requests per node 1–5 (%)\nsimulator", "emulation", "Mean / p95 (ms)\nsimulator", "emulation"]]
for p in POL:
    e = emu.loc[p]
    erows.append([p, share(e.sim_share), share(e.emu_share), f"{e.sim_mean_ms:.0f} / {e.sim_p95_ms:.0f}", f"{e.emu_mean_ms:.0f} / {e.emu_p95_ms:.0f}"])
S += [table(erows, [2.5 * cm, 5 * cm, 3.6 * cm, 2.9 * cm, 3 * cm], fs=7.5), Paragraph("Table 4. Emulation against simulator (emulation_vs_sim.csv).", CAP), Spacer(1, 6),
      P("<b>The emulation confirms the simulator only in part.</b> The node choices agree for Random (roughly even) and Nearest (almost everything to node 1), "
        "although the latencies of Nearest differ considerably. They do <b>not</b> agree for LAA-FNS or Least-loaded: both send most requests to nodes 1 and 2 "
        "in the containers, unlike in the simulator. "
        f"In the emulation LAA-FNS is close to Least-loaded ({emu.loc['LAA-FNS'].emu_mean_ms:.0f} vs {emu.loc['Least-loaded'].emu_mean_ms:.0f} ms mean), a much smaller gap than in the simulator, too small to judge from one short run. "
        "A likely cause, read from the code and <i>not tested</i>: an emulated node's heartbeat reports only busy or idle (0 or 1) as utilisation, "
        "so idle nodes often tie and ties go to the first node. With one short run per policy, these numbers are a check of behaviour, not a performance measurement. "
        "Table 4 is from our second run, made only to capture an updated dashboard; scheduler and containers were unchanged. In the first run LAA-FNS and Least-loaded both averaged about 64 ms."),
      img(f"{F}/grafana_dashboard.png", W, "Figure 9. Grafana dashboard of the emulation: latency, suspected imbalances (average unaccounted energy per area), inspection outcomes and requests per node.")]

S += [Paragraph("6. Relation to Assignments 2 and 3", H1),
      P("This project implements the Assignment 1 design, as the proposal requires, with its own simulator; it does not reuse the Assignment 2 simulator. "
        "The main differences are:")]
CELL2 = ParagraphStyle("CELL2", parent=CELL)
arows = [["Aspect", "Assignment 2", "This project"],
         ["Weights", "0.60/0.20/0.10/0.10", "same"],
         ["Run length, seeds", "60 simulated minutes, 10 seeds", "120 s, 10 seeds"],
         ["Offered load", "0.30–0.85 of capacity", "about 3–12% of fleet CPU capacity"],
         ["Fog nodes", "800–1400 MIPS, one FIFO queue each", "1–8 cores, priority queue of limited length, background load"],
         ["Work per request", "about 600 million instructions (about 0.55 s)", "40 ms on a speed-1.0 CPU"],
         ["Eligibility", "7 neighbouring candidates per area; deadline filter for urgent requests", "data-access list, authorization, heartbeat, queue space; no deadline filter"],
         ["Metric updates", "snapshots every 100 ms, smoothing 0.2", "per response, smoothing 0.3, old estimates fade"],
         ["Theft threshold", "3 × combined measurement uncertainty", "mean + 3 sd per area (as the proposal states)"],
         ["Scenarios", "includes mixed conditions", "includes similar nodes (as the proposal states)"],
         ["p95 gain over Least-loaded", "-0.2% to 9.1%", f"{min(het('Least-loaded')):.1f}% to {max(het('Least-loaded')):.1f}% heterogeneous; {sim_ll.reduction_pct:.1f}% similar nodes"]]
S += [table([[Paragraph(c, CELL2) for c in r] for r in arows], [3.4 * cm, 6.3 * cm, 6.8 * cm]), Paragraph("Table 5. Assignment 2 compared with this project. The Assignment 2 gain range is computed from its Table 6.", CAP), Spacer(1, 6),
      P("Because the workload, node and network models differ, the two sets of numbers are not directly comparable, and we have not isolated which difference "
        "causes the gap in gains. <b>Assignment 3</b> adds task migration after dispatch. Migration is not part of the project proposal, so it is out of scope here.")]

S += [Paragraph("7. Limitations and Honest Notes", H1)] + bullets([
    "<b>Data:</b> the Irish CER trial requires a data-use agreement and could not be downloaded. Load profiles are <i>synthetic</i> with CER-like structure (30-minute kWh, daily/weekly cycles, household scale, appliance noise). "
    "<font face='Courier'>data.load_cer_profiles</font> accepts real CER data converted to a NumPy array. Detection numbers therefore describe our noise model (1% meter error, 5% loss-model error), not real grids.",
    "<b>Simulation:</b> the latency results come from the simulator with assumed node and link parameters; absolute values and the size of the gains depend on them. The emulation did not clearly reproduce the gain of LAA-FNS.",
    "<b>Estimator:</b> the proposal mentions moving averages of round-trip time, queue length and processing time. Round-trip and processing time are averaged; queue length is the current number of outstanding requests.",
    "<b>Deadline:</b> the optional deadline eligibility filter of Assignment 1 is not implemented; deadlines are only used to score results.",
    "<b>Run length and load:</b> runs are 120 s, and even 'High load' uses only about 12% of the fleet's CPU capacity; it is 'high' for the weak nearby nodes, not for the fleet. Behaviour near total saturation was not studied.",
    "<b>Baseline fairness:</b> baselines share LAA-FNS's eligibility filter and heartbeat-based failure detection, so the comparison measures the ranking rule only.",
    f"<b>Detection:</b> a 30-minute window with a mean + 3 sd threshold is weak below 2% theft and has about {fpr0.mean()*100:.1f}% false positives; a persistent-alert rule or longer windows might help and were not evaluated.",
    "<b>Debugging note:</b> an early version of the estimator let one lost packet mark a node as 2 s slow forever; this was a real bug that made LAA-FNS no better than Least-loaded, and fixing it (two-timeout suspicion, probation, ageing of estimates) is part of the delivered design.",
    "<b>Environment note:</b> on the original development machine numpy's hugepage <i>madvise</i> corrupted large arrays; <font face='Courier'>hugepage_fix.py</font> disables it and is imported before numpy."])

S += [Paragraph("8. Conclusion", H1),
      P("A latency-aware, eligibility-aware node selection rule reduced tail latency of electricity-theft detection requests in the simulator when fog nodes differed in load or link delay, "
        f"kept timely completion at about {np.mean(laa_ontime):.0f}%, and cost {o10:.3f} ms per decision with 10 nodes. On identical nodes it was slightly slower than Least-loaded and Random, "
        "and the small container emulation did not clearly reproduce its advantage. "
        "The physical energy-balance detector finds thefts of 5% or more without any labeled theft history, and treats imbalances only as suspected cases for inspection.")]

S += [Paragraph("9. How to Reproduce", H1),
      P("On Windows (PowerShell), from the repository root: <font face='Courier'>python -m venv .venv</font>, then "
        "<font face='Courier'>.venv\\Scripts\\python -m pip install -r laafns\\requirements.txt</font>. Run "
        "<font face='Courier'>.venv\\Scripts\\python laafns\\src\\experiments.py</font> (about 1 minute on our PC) to write <font face='Courier'>laafns\\results\\*.csv</font>, then "
        "<font face='Courier'>figures.py</font>, <font face='Courier'>codeshots.py</font>, <font face='Courier'>build_report.py</font> and <font face='Courier'>build_pptx.py</font> "
        "from the same folder. Tests: <font face='Courier'>.venv\\Scripts\\python -m pytest laafns\\tests -q</font>. The emulation runs in Linux/WSL with Docker Compose (see the README).")]
S += [Paragraph("References", H1)] + [Paragraph(t, CAP) for t in [
    "[1] F. Bonomi, R. Milito, J. Zhu, and S. Addepalli, “Fog computing and its role in the Internet of Things,” Proc. MCC Workshop on Mobile Cloud Computing, 2012, pp. 13–16.",
    "[2] D. Labate, D. Thakur, and G. Fortino, “Towards secure and scalable energy theft detection: A federated learning approach for resource-constrained smart meters,” arXiv:2602.16181, 2026.",
    "[3] B. Kar, W. Yahya, Y.-D. Lin, and A. Ali, “A survey on offloading in federated cloud-edge-fog systems with traditional optimization and machine learning,” arXiv:2202.10628."]]


def footer(c, d):
    c.saveState(); c.setFont("Helvetica", 7.5); c.setFillColor(colors.HexColor("#666"))
    c.drawString(2 * cm, 1.2 * cm, "LAA-FNS | CS-335 IoT | Team The NextStep"); c.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {d.page}"); c.restoreState()


SimpleDocTemplate(OUTPDF, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=2 * cm,
                  title="LAA-FNS Project Report", author="Team The NextStep").build(S, onFirstPage=footer, onLaterPages=footer)
print("wrote", os.path.abspath(OUTPDF))
