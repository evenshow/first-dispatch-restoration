"""Compare first dispatches chosen under three travel models for a synthetic network."""

import argparse
import csv
import json
import sys
from pathlib import Path


GUIDES = ("normal", "physical", "signal")
PAIRS = (("normal", "signal"), ("normal", "physical"), ("physical", "signal"))
TIE_TOLERANCE = 1.44e-8


def best_firsts(options, objective):
    """Return all first assignments within the study tolerance, in tie-break order."""
    scores = {first: result[objective]["score"] for first, result in options.items()}
    cutoff = min(scores.values()) + TIE_TOLERANCE
    return sorted(first for first, score in scores.items() if score <= cutoff)


def sites(first):
    """List the assigned sites without the crew labels or the idle marker."""
    return sorted(int(job) for job in first.split("|") if job != "-1")


def compare(simulation):
    groups = {}
    for entry in simulation["results"]:
        crew_count = entry["crews"]
        by_guide = groups.setdefault(crew_count, {guide: {} for guide in GUIDES})
        guide = GUIDES[entry["guide"]]
        by_guide[guide][entry["first"]] = entry["best"]
    if not groups:
        raise ValueError("Expected a full enumeration with first-dispatch results.")

    for crews, options in sorted(groups.items()):
        evaluation = options["signal"]
        if not evaluation or any(group.keys() != evaluation.keys() for group in options.values()):
            raise ValueError("The three travel models must contain the same first dispatches.")
        setting = {
            "family": simulation["family"], "seed": simulation["seed"], "crews": crews,
            "work": simulation["work"], "road": simulation["damaged"],
            "signal": simulation["signal"], "variant": simulation["variant"],
        }
        for objective in ("power", "equal"):
            tag = "exact_" + objective
            choices = {guide: best_firsts(group, tag) for guide, group in options.items()}
            minimum = min(result[tag]["score"] for result in evaluation.values())
            for guide_a, guide_b in PAIRS:
                ties_a, ties_b = choices[guide_a], choices[guide_b]
                first_a, first_b = ties_a[0], ties_b[0]
                # Fix each selected first dispatch and optimise its continuation with signal-aware travel.
                a = evaluation[first_a][tag]
                b = evaluation[first_b][tag]
                gap = a["score"] - b["score"]
                different_sites = sites(first_a) != sites(first_b)
                yield {
                    **setting, "pair": f"{guide_a}-{guide_b}", "objective": objective,
                    "search": "exact", "a": first_a, "b": first_b,
                    "ties_a": ";".join(ties_a), "ties_b": ";".join(ties_b),
                    "same": first_a == first_b, "overlap": bool(set(ties_a).intersection(ties_b)),
                    "swap": first_a != first_b and not different_sites, "different_sites": different_sites,
                    "value_a": a["score"], "value_b": b["score"], "gap": gap,
                    "power_a": a["power"], "power_b": b["power"], "power_gap": a["power"] - b["power"],
                    "passenger_gap": a["passenger"] - b["passenger"],
                    "relative_gap": gap / a["score"] if a["score"] else None,
                    "regret_a": a["score"] - minimum, "regret_b": b["score"] - minimum,
                    "plan_a": a["plan"], "plan_b": b["plan"],
                }


def write_csv(rows, stream):
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path, help="JSON output files from the synthetic solver")
    parser.add_argument("--output", type=Path, help="Write CSV here (default: standard output)")
    args = parser.parse_args()
    if args.output and args.output.resolve() in {path.resolve() for path in args.runs}:
        parser.error("The output CSV must have a different path from the input files.")
    rows = []
    for path in args.runs:
        with path.open(encoding="utf-8") as stream:
            rows.extend(compare(json.load(stream)))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", newline="", encoding="utf-8") as stream:
            write_csv(rows, stream)
    else:
        write_csv(rows, sys.stdout)


if __name__ == "__main__":
    main()
