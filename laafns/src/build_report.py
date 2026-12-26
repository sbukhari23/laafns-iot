"""Build the project report PDF from results/, figures/ and the source code."""
import hugepage_fix  # noqa: F401
import os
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
        f"{red[(red.metric=='p95_ms')&(red.scenario!='Similar nodes')&(red.baseline=='Least-loaded')].reduction_pct.min():.0f}–"
        f"{red[(red.metric=='p95_ms')&(red.scenario!='Similar nodes')&(red.baseline=='Least-loaded')].reduction_pct.max():.0f}% against Least-loaded and "
        f"{red[(red.metric=='p95_ms')&(red.scenario!='Similar nodes')&(red.baseline=='Random')].reduction_pct.min():.0f}–"
        f"{red[(red.metric=='p95_ms')&(red.scenario!='Similar nodes')&(red.baseline=='Random')].reduction_pct.max():.0f}% against Random. "
        "When the nodes are nearly identical it gains almost nothing, as expected. The energy-balance detector reaches recall ≈ 1.0 for theft of "
        "5% of area energy or more, and is weak below 2%. A discrepancy is treated as a <i>suspected imbalance</i> for inspection, not as proof of theft.")]

S += [Paragraph("1. Introduction and Goal", H1),
      P("Theft-detection research mostly improves classifier accuracy on consumption data. It rarely treats response time or the choice of "
        "compute node as design variables, while generic fog-offloading work handles arbitrary tasks without metering-specific rules. "
        "This project implements and tests the Assignment 1 design without hardware. The contributions are: (1) a physical energy-balance "
        "detector that needs no labeled theft history; (2) the LAA-FNS scheduler with eligibility rules and per-request re-evaluation; "
        "(3) a SimPy model of the network and fog layer; (4) a small Docker emulation stack (written, see limitations); and (5) a reproducible evaluation with confidence intervals.")]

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
        "<b>Step 2, score.</b> The remaining nodes are ranked by score = 0.50·L + 0.25·W + 0.10·C + 0.15·R, where each term is min-max normalised "
        "over the eligible set: L is the estimated latency (moving average of measured round-trip transport time plus processing time, and queueing if all cores are busy), "
        "W the outstanding requests per core, C the communication cost, and R the utilisation reported by the heartbeat. High-priority requests shift weight "
        "toward latency. <b>Step 3, feedback.</b> Each response updates exponential moving averages (α=0.3). Measurements fade back to the static prior with a 15 s time "
        "constant so that a node that was slow earlier is re-tested, and a node is suspected only after two consecutive timeouts, because a single timeout may be packet loss."),
      img(f"{F}/code/eligibility.png", 0.9 * W, "Listing 4. scheduler.py: eligibility filter (shared by all four policies)."),
      img(f"{F}/code/laafns_score.png", 0.95 * W, "Listing 5. scheduler.py: the LAA-FNS score and selection."),
      img(f"{F}/code/feedback.png", 0.9 * W, "Listing 6. scheduler.py: measurement feedback, probation after repeated timeouts."),
      P("<b>Baselines.</b> Random picks uniformly among eligible nodes; Nearest picks the lowest configured propagation delay; Least-loaded picks the lowest "
        "(outstanding + reported utilisation)/cores. All three use the same eligibility filter, so the comparison isolates the ranking rule.")]

fleet = [["Node profile", "Cores", "Speed", "One-way prop. delay", "Bandwidth", "Cost", "Bg load"]]
from scenarios import heterogeneous_fleet  # noqa: E402
cores = [1, 1, 2, 2, 2, 2, 4, 4, 4, 8]; speed = [0.8, 1.0, 1.0, 1.2, 1.0, 1.5, 1.0, 1.2, 1.5, 2.0]
prop = [2, 3, 4, 6, 8, 12, 18, 25, 35, 50]; bw = [12, 12, 10, 10, 8, 8, 6, 5, 5, 4]; cost = [1, 1, 1.5, 1.5, 2, 2, 3, 3, 4, 5]; bg = [.45, .35, .2, .3, .1, .25, .15, .05, .1, .05]
for i in range(10):
    fleet.append([f"P{i+1}", cores[i], speed[i], f"{prop[i]} ms", f"{bw[i]} MB/s", cost[i], f"{bg[i]:.2f}"])

S += [Paragraph("3. Experimental Setup", H1),
      P("The heterogeneous fleet has nearby nodes that are weak and busy, and distant nodes that are strong and idle, which is the usual edge-versus-cloud trade-off. "
        "Profiles are randomly assigned to node indices for each run, and each node sees 6–8 of the 10 areas (every area is served by at least 3 authorized nodes). "
        "Processing work is 40 ms on a speed-1.0 CPU; one request carries 4 kB. Each run simulates 120 s of Poisson arrivals followed by a 5 s drain."),
      table(fleet, [2.6 * cm, 1.4 * cm, 1.4 * cm, 3.4 * cm, 2.4 * cm, 1.4 * cm, 1.8 * cm]), Spacer(1, 6)]
sc_rows = [["Scenario", "Rate", "Event", "Fleet"],
           ["Low load", "25 req/s", "none", "heterogeneous"], ["High load", "110 req/s", "none (4.4× the Low-load rate; ≈12% of aggregate fleet capacity, but individual weak nodes saturate)", "heterogeneous"],
           ["Congested links", "60 req/s", "+120 ms delay, +5% loss on 5 nearest nodes, 30–70% of run", "heterogeneous"],
           ["Node failure", "60 req/s", "3 strong nodes down 30–70% of run", "heterogeneous"],
           ["Mixed priority", "70 req/s", "25% high-priority (authorized nodes only, 250 ms deadline)", "heterogeneous"],
           ["Similar nodes", "60 req/s", "none (control)", "10 identical nodes"]]
CELL = ParagraphStyle("CELL", parent=B, fontSize=8, leading=10, alignment=0, spaceAfter=0)
sc_rows = [[Paragraph(str(c), CELL) for c in r] for r in sc_rows]
S += [table(sc_rows, [3 * cm, 2.1 * cm, 8.4 * cm, 3 * cm]), Spacer(1, 6),
      P("Each scenario × policy uses the same 10 seeds (seed controls dataset, fleet assignment and arrivals, so policies see identical conditions). We report the mean with a "
        "95% Student-t confidence interval over the 10 runs, and paired t-tests for latency reduction. Weight sensitivity uses 10 <i>different</i> seeds so that no weights are tuned on the evaluation seeds. "
        "Defaults were fixed in advance and were not tuned.")]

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
sim = red[(red.scenario == "Similar nodes") & (red.baseline == "Least-loaded") & (red.metric == "p95_ms")].iloc[0]
S += bullets([
    "<b>Heterogeneous fleets:</b> LAA-FNS has the lowest p95 in every heterogeneous scenario. The gain over Least-loaded is largest under congested links "
    f"({red[(red.scenario=='Congested links')&(red.baseline=='Least-loaded')&(red.metric=='p95_ms')].iloc[0].reduction_pct:.0f}%), where it learns from measured round-trip time that the nearby nodes became slow, "
    "while Least-loaded only sees queue lengths.",
    f"<b>Similar nodes (control):</b> the gain over Random is only {red[(red.scenario=='Similar nodes')&(red.baseline=='Random')&(red.metric=='p95_ms')].iloc[0].reduction_pct:.1f}% and LAA-FNS is "
    f"{abs(sim.reduction_pct):.1f}% <i>slower</i> than Least-loaded at p95 (p = {sim.p_value:.2f}); with no differences to exploit, the extra score terms only add noise. This matches the expectation in the proposal.",
    "<b>Nearest-node is poor here by construction:</b> nearby nodes are the weak, busy ones in this fleet. In a fleet where the nearest node is also the strongest it would perform far better; the large reductions against Nearest should not be over-interpreted."])
S += [img(f"{F}/completion.png", 0.85 * W, "Figure 5. Share of requests answered within their deadline."),
      P("Completion is about 99% for all policies because the loss rate is low and failed nodes are detected by missed heartbeats; the policies differ mainly in "
        "whether answers arrive <i>in time</i>: Nearest misses the 500 ms deadline for 19–37% of requests, Random for up to 5.5% under high load. "
        "In the node-failure scenario all policies lose the requests that are in flight when the nodes fail, before the heartbeat timeout removes them.")]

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
S += [P(f"Results are moderately sensitive to the weights. Ignoring latency (no latency term, or w<sub>lat</sub> = 0) is clearly worse under congestion "
        f"({sc_['no latency term']:.0f} ms vs {sc_['default (0.5,.25,.1,.15)']:.0f} ms p95), and a cost-heavy setting hurts in both scenarios. The default is not optimal in every case: equal weights give a lower p95 under high load "
        f"({sh['equal']:.0f} vs {sh['default (0.5,.25,.1,.15)']:.0f} ms) but a worse one under congestion ({sc_['equal']:.0f} vs {sc_['default (0.5,.25,.1,.15)']:.0f} ms). "
        "We kept the default fixed in advance rather than tuning it to the results; an operator could choose weights per deployment.")]
S += [Paragraph("4.5 Scheduler overhead", H2), img(f"{F}/overhead.png", 0.55 * W, "Figure 8. Decision time versus number of candidate nodes (single-threaded Python).")]
o10 = ov[(ov.nodes == 10) & (ov.policy == "LAA-FNS")].overhead_ms.iloc[0]; o1k = ov[(ov.nodes == 1000) & (ov.policy == "LAA-FNS")].overhead_ms.iloc[0]
o10b = ov[(ov.nodes == 10) & (ov.policy == "Least-loaded")].overhead_ms.iloc[0]
S += [P(f"With 10 nodes LAA-FNS takes {o10:.3f} ms per decision (Least-loaded {o10b:.3f} ms), grows linearly, and reaches {o1k:.1f} ms at 1000 nodes. "
        "This is far below the 100 ms request latencies, so the scheduling overhead is negligible at the intended scale.")]

S += [Paragraph("5. Emulation Check (Docker)", H1),
      P("The <font face='Courier'>emulation/</font> folder holds a Docker Compose setup: Mosquitto broker, five fog-node containers with CPU quotas, "
        "<font face='Courier'>tc netem</font> delay/jitter/loss on each node's interface and <font face='Courier'>stress-ng</font> background load, a scheduler service that runs the <i>same</i> "
        "Python policy classes as the simulator, and InfluxDB + Grafana. The scheduler writes latency, alert (<i>suspected imbalance</i>) and inspection outcome "
        "(<i>confirmed theft</i> or <i>false alarm</i>) measurements, and a provisioned Grafana dashboard shows them separately. "
        "<font face='Courier'>compare_emulation_sim.py</font> compares per-node request shares and latency against the SimPy model of the same five-node fleet."),
      img(f"{F}/code/compose.png", 0.95 * W, "Listing 7. docker-compose.yml: fog-node definitions (CPU quota, speed, netem delay, background load)."),
      img(f"{F}/code/entrypoint.png", 0.95 * W, "Listing 8. entrypoint.sh: tc-netem and stress-ng set-up inside each container."),
      P("<b>Status: this part was written but not executed.</b> The development machine had Docker but no Docker Compose plugin, and installing one was not possible in the working session. "
        "Therefore no emulation results are reported and the claim 'scheduler decisions match the simulator' is <b>not verified</b> here. "
        "Run <font face='Courier'>emulation/run_emulation.sh</font> on a machine with Docker Compose v2 to produce <font face='Courier'>results/emulation_vs_sim.csv</font>.")]

S += [Paragraph("6. Limitations and Honest Notes", H1)] + bullets([
    "<b>Data:</b> the Irish CER trial requires a data-use agreement and could not be downloaded. Load profiles are <i>synthetic</i> with CER-like structure (30-minute kWh, daily/weekly cycles, household scale, appliance noise). "
    "<font face='Courier'>data.load_cer_profiles</font> accepts real CER data converted to a NumPy array. Detection numbers therefore describe our noise model (1% meter error, 5% loss-model error), not real grids.",
    "<b>Simulation, not measurement:</b> all latency numbers come from the simulator with assumed node and link parameters; absolute values and the size of the gains depend on them. The qualitative pattern (gain with heterogeneity, none without) is the robust finding.",
    "<b>Baseline fairness:</b> baselines share LAA-FNS's eligibility filter and heartbeat-based failure detection. Without them the baselines would look worse, so the reported reductions are conservative with respect to that component.",
    "<b>Load level:</b> even 'High load' uses only about 12% of the whole fleet's CPU capacity; it is 'high' for the weak nearby nodes, which saturate quickly, not for the fleet. Behaviour near total saturation was not studied.",
    "<b>Detection:</b> a 30-minute window with a mean + 3 sd threshold is weak below 2% theft and has ≈1.7% false positives; a persistent-alert rule or longer windows would help and were not evaluated.",
    "<b>Debugging note:</b> an early version of the estimator let one lost packet mark a node as 2 s slow forever; this was a real bug that made LAA-FNS no better than Least-loaded, and fixing it (two-timeout suspicion, probation, ageing of estimates) is part of the delivered design.",
    "<b>Environment note:</b> on the development machine numpy's hugepage <i>madvise</i> corrupted large arrays; <font face='Courier'>hugepage_fix.py</font> disables it and is imported before numpy."])

S += [Paragraph("7. Conclusion", H1),
      P("A latency-aware, eligibility-aware node selection rule reduces tail latency of electricity-theft detection requests when fog nodes differ in load or link delay, "
        "keeps timely completion near 99%, adds under 0.1 ms per decision (10 nodes), and gives no meaningful benefit when nodes are similar. "
        "The physical energy-balance detector finds thefts of 5% or more without any labeled theft history, and treats larger imbalances only as suspected cases for inspection.")]

S += [Paragraph("8. How to Reproduce", H1),
      P("<font face='Courier'>python -m venv .venv &amp;&amp; .venv/bin/pip install -r requirements.txt</font>; "
        "<font face='Courier'>python src/experiments.py</font> (≈ 4 min, 8 cores) writes <font face='Courier'>results/*.csv</font>; "
        "<font face='Courier'>python src/figures.py</font>, <font face='Courier'>src/build_report.py</font> and <font face='Courier'>src/build_pptx.py</font> regenerate the figures, this report and the slides.")]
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
