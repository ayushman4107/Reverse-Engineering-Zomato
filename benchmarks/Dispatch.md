# When should a rider take the second order first?

**Ayushman Ghosh, IIIT Pune**

A rider is at a kitchen. The oldest order needs another 20 minutes. A newer order is packed. Can the rider deliver it and return before the first meal is ready?

## What the running shop actually did

The [two-order test](../tests/integration/queue_probe.py) placed two orders at Bowl House while both riders were offline. The kitchen accepted A with a 30-minute estimate, then accepted B and marked it ready.

| Available riders | A, cooking | B, ready |
| --- | --- | --- |
| None | Unassigned | Unassigned |
| First rider comes online | Assigned | Unassigned |
| Second rider comes online | Assigned | Assigned |

The [queue query](../backend/dispatch/dispatch.py) takes at most one waiting ticket per free rider, oldest first. The [matching algorithm](../backend/dispatch/allocation.py) only sees these tickets. With one free rider it never considers B. The control confirms B was eligible. This test checks the decision, without measuring actual delivery times.

## A possible alternative

![Worked example showing both delivery sequences on the same time scale](../docs/images/dispatch-comparison.png)

This separate example assumes 20 minutes until A is ready, six minutes of one-way travel for A and four for B. Each order needs 90 seconds at pickup and 60 seconds at handover. Delivering B and returning takes 10½ minutes. Even allowing 25% extra travel and a five-minute early finish for A, the rider can be back in 12½ minutes, before minute 15.

The [simulation](queue_window.py) compares three policies. Oldest first reserves the rider for A. Ready first always sends B first. Protected return sends B first only if the following inequality holds, with times in seconds.

    150 + 2 × ceil(1.25 × estimated one-way travel to B) ≤ estimated remaining prep for A − 300

The allowances are experimental choices. The deployed shop still uses oldest first.

## What changes under uncertainty?

The simulator draws 10,000 pairs with seed 411 and reuses them across all conditions. Each starts with a single rider at the kitchen. Remaining preparation is sampled uniformly from 5, 10, 15, 20 and 30 minutes. One-way trips vary uniformly from 120 to 600 whole seconds. Errors are independent uniform draws within each scenario's bounds. Return travel matches outward travel. The rider becomes available immediately after handover.

Each saving compares completion times for both orders against oldest first, holding actual trip times fixed. The denominator includes all 20,000 orders in the scenario, including unchanged assignments. A negative individual saving means a delay.

| Protected return scenario | B sent first | Older orders delayed | Older orders delayed over 5 min | Mean seconds saved per order |
| --- | ---: | ---: | ---: | ---: |
| Exact forecasts | 2,813 | 0 | 0 | 340.14 |
| Prep ±5 min, travel ±25% | 2,813 | 0 | 0 | 339.54 |
| Prep ±10 min, travel ±50% | 2,813 | 131 | 11 | 338.14 |
| Second rider at 3 min, errors within ±5 min and ±25% | 2,813 | 0 | 0 | 25.32 |

In the bounded case, **ready first saved 13.55 minutes per order but delayed 4,674 older orders**. Protected return saved 5.66 minutes per order. Zero delays follow from the bounds by construction. The worst older-order delay reached 386 seconds under severe errors. The experiment models a second rider who arrives at the same kitchen after three minutes. The rule cannot anticipate that arrival, which explains why the decision count stays fixed.

[Complete results for all three policies](results/queue_window.csv)

## A different failure mode: biased forecasts

In a [separate two-rider test](pickup_delay.py), adding ten minutes to one kitchen estimate changed 241 of 2,000 assignments. Of those 241, 143 were slower, 74 faster and 24 tied. The average increase across all orders was 6.024 seconds. This measures how a change in the input affects matching even when both jobs are considered. [Forecast sensitivity results](results/pickup_delay.csv)

## What remains unknown

How often do these conditions occur on a commercial platform? Does its dispatch system consider alternative orders before committing a rider? Tiffin Lane cannot answer those questions for Zomato. A real evaluation would need authorised, de-identified records of eligible orders, kitchen times, rider availability and decisions at the same instant. It should also measure repeated deferrals, rider earnings and travel to the next job. A two-order model cannot capture those effects.

## Reproduce the study

From the repository root, run the first two commands using Python 3.12. They regenerate the CSV files locally. The last two commands require Docker and free loopback ports 28711–28713. The probe creates and removes its own disposable shop.

```sh
python -m benchmarks.queue_window
python -m benchmarks.pickup_delay
python -m tools.cluster build
python -m tests.integration.queue_probe
```

To regenerate the static figures on Windows with Calibri and Pillow, run `python docs/figures.py`. With python-docx installed, `python docs/report.py` rebuilds the Word report from the saved figures and phone captures.
