"""Draw Figures 1–3 from the synthetic dispatch results."""

import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "data" / "tables"
INK = "#17384a"
TEAL = "#007c78"
RUST = "#bc623e"
GRAY = "#647582"


def save_figure(figure, path):
    figure.savefig(path, bbox_inches="tight")
    plt.close(figure)


def panel_title(axis, label):
    axis.set_title(label, loc="left", fontweight="bold", fontsize=10, pad=10)


def first_dispatch_figure(timelines):
    case = timelines.loc[timelines["example"] == "Largest"]
    crew_count = int(case["crews"].iloc[0])
    figure, (trips, recovery) = plt.subplots(
        2, 1, figsize=(8.1, 5.9), layout="constrained", height_ratios=[1.2, 1], sharex=True
    )

    for row, (guide, name, color, style) in enumerate([
        ("normal", "Normal-road first", RUST, "--"),
        ("signal", "Signal-aware first", TEAL, "-"),
    ]):
        events = case.loc[case["selected_by"] == guide].sort_values("t")
        for (crew, _job), job_events in events.groupby(["crew", "job"]):
            times = job_events.set_index("type")["t"]
            y = row * (crew_count + 0.5) + crew
            trips.plot([times["depart"], times["arrive"]], [y, y],
                       lw=3, color=GRAY, solid_capstyle="butt")
            trips.plot([times["arrive"], times["complete"]], [y, y],
                       lw=6, color=color, solid_capstyle="butt")
            trips.plot(times["complete"], y, "|", ms=10, color=INK)
        completions = events.loc[events["type"] == "complete"].sort_values("t")
        recovery.step(
            [0, *completions["t"], case["t"].max()],
            [events["service"].iloc[0], *completions["service"], completions["service"].iloc[-1]],
            where="post", label=name, color=color, lw=2, ls=style,
        )

    trips.set_yticks(
        [row * (crew_count + 0.5) + crew for row in range(2) for crew in range(crew_count)],
        [f"{name} · crew {crew+1}" for name in ["Normal", "Signal-aware"] for crew in range(crew_count)],
    )
    panel_title(trips, "A   Crew travel and on-site repair after committing the first jobs")
    trips.legend(handles=[Line2D([], [], color=GRAY, lw=3, label="Travel"),
                          Line2D([], [], color=INK, lw=6, label="Site work")],
                 loc="center", ncol=2, frameon=False)
    panel_title(recovery, "B   Weighted electricity service during the same two schedules")
    recovery.set(xlabel="Minutes after first dispatch", ylabel="Fraction of service available",
                 ylim=(-0.025, 1.05))
    recovery.legend(frameon=False)
    return figure


def loss_distribution_figure(primary):
    figure, (networks, exceedance) = plt.subplots(1, 2, figsize=(9.2, 4), layout="constrained")
    power = primary.loc[primary["objective"] == "power"]
    for index, pair in enumerate(["normal-signal", "normal-physical", "physical-signal"]):
        network_means = power.loc[power["pair"] == pair].groupby("seed")["gap"].mean()
        jitter = np.linspace(-0.16, 0.16, len(network_means))
        networks.scatter(index + jitter, network_means, s=18, color=TEAL, alpha=0.7)
        networks.plot(index, network_means.mean(), marker="D", ms=6, color=INK)
    networks.set_xticks([0, 1, 2], ["Normal to\nsignal", "Normal to\nphysical", "Physical to\nsignal"])
    networks.axhline(0, color=GRAY, lw=0.8)
    networks.set_ylabel("Paired electricity difference (minutes)")
    panel_title(networks, "A   Each point represents one network")

    comparison = power.loc[power["pair"] == "normal-signal"]
    for crews, label, color, style in [(1, "1 crew", RUST, "--"), (2, "2 crews", TEAL, "-")]:
        gaps = comparison.loc[comparison["crews"] == crews, "gap"].round(8).to_numpy()
        thresholds = np.r_[0, np.unique(gaps[gaps > 0])]
        fractions = [(gaps > max(threshold, 1.44e-8)).mean() for threshold in thresholds]
        exceedance.step(thresholds, fractions, where="post", color=color, ls=style, label=label)
    exceedance.set(xlabel="Electricity difference threshold (minutes)",
                   ylabel="Fraction of conditions above threshold", ylim=(-0.025, 1))
    panel_title(exceedance, "B   How often the first dispatch matters")
    exceedance.legend(frameon=False)
    return figure


def road_conditions_figure(pairs, cross_evaluation):
    figure, (reselect, keep_first) = plt.subplots(1, 2, figsize=(9, 4.5), layout="constrained")
    factorial = pairs.query("pair == 'normal-signal' and objective == 'power' and variant == 'base'")
    road_and_signal = [(0, 0), (0, 1), (1, 0), (1, 1)]
    for work, offset, color, hatch in [(30, -0.16, TEAL, None), (120, 0.16, RUST, "///")]:
        means = factorial.loc[factorial["work"] == work].groupby(["road", "signal"])["gap"].mean()
        reselect.barh(
            np.arange(4) + offset, means.reindex(road_and_signal), height=0.28, color=color,
            edgecolor=INK, linewidth=0.4, hatch=hatch, label=f"{work} min reference job",
        )
    reselect.set_yticks(range(4), ["Normal / zero", "Normal / base", "Damaged / zero", "Damaged / base"])
    reselect.set_xlabel("Mean electricity difference (minutes)")
    reselect.legend(frameon=False, fontsize=8)
    panel_title(reselect, "A   Reselect in each road / signal setting")

    fixed = cross_evaluation.query("pair == 'normal-signal' and objective == 'power'")
    settings = {
        "primary": "Primary", "physical_travel": "Physical travel", "no_signal": "Zero signal",
        "normal_roads": "No road damage", "long_work": "Long site work",
        "rapid_clearance": "Rapid clearance*", "temporary_closure": "Depot closure*",
    }
    for row, setting in enumerate(settings):
        gaps = fixed.loc[fixed["assessment"] == setting, "gap"]
        jitter = np.linspace(-0.14, 0.14, len(gaps))
        keep_first.scatter(gaps, row + jitter, s=8, alpha=0.43, color=TEAL)
        keep_first.plot(gaps.mean(), row, "D", ms=4, color=INK)
    keep_first.axvline(0, lw=0.8, color=GRAY)
    keep_first.set_yticks(range(len(settings)), list(settings.values()))
    keep_first.invert_yaxis()
    keep_first.set_xlabel("Signed electricity difference (minutes)")
    panel_title(keep_first, "B   Keep the primary first dispatches")
    return figure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs", help="Folder for PDF figures")
    output = parser.parse_args().output_dir
    output.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False,
        "axes.spines.right": False, "axes.labelcolor": INK, "text.color": INK,
        "xtick.color": INK, "ytick.color": INK, "savefig.facecolor": "white", "pdf.fonttype": 42,
    })
    save_figure(first_dispatch_figure(pd.read_csv(TABLES / "case_timelines.csv")), output / "Fig1.pdf")
    save_figure(loss_distribution_figure(pd.read_csv(TABLES / "primary_dispatches.csv")), output / "Fig2.pdf")
    save_figure(road_conditions_figure(pd.read_csv(TABLES / "synthetic_pairs.csv"),
                                       pd.read_csv(TABLES / "cross_evaluation.csv")), output / "Fig3.pdf")


if __name__ == "__main__":
    main()
