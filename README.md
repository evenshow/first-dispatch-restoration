# First crew dispatch and post-disaster electricity restoration

Data and analysis code for *How travel assumptions affect the first crew dispatch and post-disaster electricity restoration*, by Yang Li and Liz Varga.

The study compares the first jobs assigned to repair crews under three travel models. After fixing those first jobs, each model's recommendation is evaluated under common road conditions, with the remaining jobs reallocated and reordered. Service losses are measured in equivalent deficit minutes. Losing half of electricity service for two minutes counts as one equivalent minute.

## Reproduce the main results

Run these commands from the repository root using Python 3.12.

```sh
python -m pip install -r requirements.txt
python code/summarise_results.py
python code/plot_figures.py
```

The summary reports Table 3 from the 24 synthetic networks and the London dispatch comparison. In the primary electricity comparison, normal-road and signal-aware guidance give different first assignments in 16 of 48 network and crew conditions. Across all 48, the mean difference is 1.26 equivalent minutes. The plotting command writes Figures 1–3 to `outputs/`.

## Run the synthetic simulator

Node.js 22 runs the simulator without additional packages. The four-job example exercises the same program as the eight-job study networks.

```sh
node code/enumerate.js data/networks/example_four_jobs.json outputs/example.json 30 1 1 base
python code/compare_dispatches.py outputs/example.json --output outputs/example_comparisons.csv
```

The comparison command writes one row per crew count, pair of travel models and service objective. To reproduce 12 rows of `primary_dispatches.csv`, replace the example input with an eight-job study network such as `data/networks/modular_740100_8.json` and run both commands. Match rows using the network seed, crew count, model pair and objective.

The four arguments after the simulator output path set the reference job duration (30 or 120 minutes), road damage (0 or 1), signal effects (0 or 1) and clearance scenario. Use `base` for the standard clearance schedule, `legacy` for 60-fold faster clearance, or `closure` for a 45-minute closure at the first depot. The simulator evaluates one and two crews and all three travel models in each run. In its JSON results, guide 0 is normal-road, 1 is physical-road and 2 is signal-aware.

## Data guide

| File | Contents and use |
| --- | --- |
| `data/networks/*_8.json` | The eight-job simulation inputs for each of 24 networks across three layouts. The family and seed identify a network in the results tables. Node and job numbers are local to each synthetic network. |
| `data/networks/example_four_jobs.json` | Small example for running the solver. The study estimates use the eight-job networks. |
| `data/tables/primary_dispatches.csv` | Table 3 and Figure 2. Each row pairs two models' first assignments for one network, crew count and objective in the primary scenario. There are 48 conditions per comparison. |
| `data/tables/case_timelines.csv` | Figure 1 uses the example labelled `Largest`. Rows record crew departures, arrivals, repair completions and the fraction of electricity service available. |
| `data/tables/synthetic_pairs.csv` | Figure 3A. Each model selects first jobs anew for each combination of repair duration, road damage and signal effects. |
| `data/tables/cross_evaluation.csv` | Figure 3B. The primary first jobs are held fixed while the evaluation conditions change and the remaining work is re-optimised. |
| `data/tables/london_dispatch.csv` | The numerical comparisons in Figure 4C–D. Each row represents one signal mapping, alternative-supply scenario and service objective. A and B identify the two candidate first dispatches. |

In the synthetic tables, `pair` gives the order of the two travel models (A then B). The `a` and `b` columns hold their selected first jobs. For two crews, the job IDs appear in depot order, separated by a vertical bar, and −1 marks an idle crew. `same` records whether the assignments coincide. `gap`, `power_gap` and `passenger_gap` are the first model's loss minus the second model's loss for the stated objective, electricity and passenger travel, respectively. A positive value favours the second model. `relative_gap` is the objective difference divided by the first model's loss. The `power` objective minimises electricity loss and `equal` gives electricity and passenger losses equal weight.

In the London table, `normal_first` and `signal_first` identify the dispatch selected under each travel model. The four `*_min` columns give the lowest loss among the four continuations for each dispatch under each model. For Figure 4C–D, subtract `signal_b_min` from `signal_a_min` to obtain the plotted difference. The paper marks settings where the two models select different first dispatches.

## London source data

The London comparison uses two first dispatches, each with four candidate continuations. The repository provides scenario-level results. The geographic inputs for the London simulation and the map panels in Figure 4A–B are available from their respective providers.

| Source | Data used |
| --- | --- |
| Environment Agency | Surface-water flood risk mapping, September 2025 release. [Dataset](https://www.data.gov.uk/dataset/0d6fa1f4-0c82-4c91-8667-a549e8e3ca2d/risk-of-flooding-from-surface-water3) |
| Ordnance Survey | Road network, watercourses and address locations. The address counts use the August 2026 release. [OS Open Roads](https://www.ordnancesurvey.co.uk/products/os-open-roads) · [OS Open Rivers](https://www.ordnancesurvey.co.uk/products/os-open-rivers) · [OS Open UPRN](https://www.ordnancesurvey.co.uk/products/os-open-uprn) |
| UK Power Networks | Primary substation distribution areas used for area-wide mapping. [Dataset](https://ukpowernetworks.opendatasoft.com/explore/dataset/ukpn_primary_postcode_area/information/) |
| Transport for London | Traffic signal inventory for site-based mapping, 12 September 2026 snapshot. [Dataset](https://www.arcgis.com/home/item.html?id=eb3465833022443ebe9964b0132bab8a) |
| Natural Earth and Historic England | Locator geography and the Trafalgar Square location record used for the London map. |
