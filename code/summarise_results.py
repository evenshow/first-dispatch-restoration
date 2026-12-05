"""Summarise the first-dispatch comparisons in Table 3 and the London case."""

from pathlib import Path

import numpy as np
import pandas as pd


TABLES = Path(__file__).resolve().parents[1] / "data" / "tables"
PAIRS = ["normal-physical", "physical-signal", "normal-signal"]
OBJECTIVES = ["power", "equal"]


def bootstrap_interval(primary):
    """Resample networks within each layout, keeping their two crew settings together."""
    network_means = primary.groupby(["family", "seed"])["gap"].mean()
    rng = np.random.default_rng(825117)
    layout_means = []
    for _, networks in network_means.groupby(level="family"):
        samples = rng.choice(networks.to_numpy(), size=(4000, len(networks)), replace=True)
        layout_means.append(samples.mean(axis=1))
    bootstrap_means = np.mean(layout_means, axis=0)
    return np.quantile(bootstrap_means, [0.025, 0.975])


def report_synthetic():
    dispatches = pd.read_csv(TABLES / "primary_dispatches.csv")
    # Ties are resolved by the lexicographic order of the assignment identifiers.
    # Later jobs are re-optimised for that assignment under signal-aware evaluation.
    dispatches["changed"] = dispatches["a"] != dispatches["b"]
    groups = dispatches.groupby(["objective", "pair"])
    summary = groups.agg(
        conditions=("changed", "size"),
        changed=("changed", "sum"),
        electricity=("power_gap", "mean"),
        passenger=("passenger_gap", "mean"),
        objective_loss=("gap", "mean"),
    )
    order = pd.MultiIndex.from_product([OBJECTIVES, PAIRS], names=["objective", "pair"])
    print("Table 3. Mean difference in equivalent minutes (first model minus second)")
    print(summary.loc[order].to_string(float_format=lambda value: f"{value:+.2f}"))

    primary = groups.get_group(("power", "normal-signal"))
    differences = primary.loc[primary["changed"], "gap"]
    lower, upper = bootstrap_interval(primary)
    print(f"\nElectricity, normal-road versus signal-aware ({len(primary)} conditions)")
    print(f"Mean difference: {primary['gap'].mean():.2f} min "
          f"(95% network-resampling interval {lower:.2f} to {upper:.2f})")
    print(f"Different first assignments: {len(differences)}. "
          f"Median difference in these conditions: {differences.median():.2f} min. "
          f"Maximum: {differences.max():.2f} min.")


def report_london():
    settings = pd.read_csv(TABLES / "london_dispatch.csv")
    print("\nLondon first dispatch by objective (normal-road versus signal-aware guidance)")
    for objective in OBJECTIVES:
        subset = settings.loc[settings["objective"] == objective]
        agree = subset["normal_first"] == subset["signal_first"]
        print(f"{objective}: same dispatch in {agree.sum()} of {len(subset)} settings.")
        if objective == "power":
            for row in subset.loc[~agree].itertuples():
                losses = {"A": row.signal_a_min, "B": row.signal_b_min}
                normal_loss = losses[row.normal_first]
                difference = normal_loss - losses[row.signal_first]
                print(f"  {row.mapping}, {row.transfer}: {row.normal_first} (normal-road) "
                      f"and {row.signal_first} (signal-aware). Under signal-aware evaluation, "
                      f"the latter saves {difference:.4f} equivalent minutes "
                      f"({100 * difference / normal_loss:.3f}% of the normal-road choice's loss).")


if __name__ == "__main__":
    report_synthetic()
    report_london()
