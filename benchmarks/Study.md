# What makes a good match?

Tiffin Lane is an independent teaching system. The weights, forecasts and dispatch policy below are our own design. We have no evidence that Zomato uses them. All outcomes below use fictional data.

## Try it

Use the [shared edition](../docs/Shared.md). In the customer app, use the sort menu beside the restaurant count. Nearest stays available. For you uses the recent meal profile and a small page-local bonus. Popular ignores the shopper's purchases. A new market may show all three in the same order.

Place an order, open the restaurant app and accept it. The order stays unassigned until an eligible rider is online. In the partner app, confirm arrival to see a time-stamped delivery range on the customer side even without location access. Mark the meal ready and pick it up. Tracking then follows the existing post-pickup sharing rules.

## How ranking works

1. Address and stock determine candidates. The browser can narrow them further. The scores are at kitchen level. A filtered dish may differ from the meal behind the score.
2. Each of the last ten receipts can supply one paid, delivered vote. A receipt at position i has weight 0.85^i, multiplied by 1 for no rating or by -2, -1, 0, 1.15 or 1.5 for one through five stars. Positive and negative totals saturate separately through x/(1+x).
3. One indexed query reads up to 512 recent deliveries, removes this user, and keeps distinct buyer and kitchen pairs with positive or missing ratings. A buyer may have another qualifying meal after a low rating. The population window differs from the personal receipt window. Three other buyers are required for a popularity signal and three shared buyers for a pair. This threshold provides support, not a privacy guarantee.
4. Content similarity uses cosine overlap of ingredient tags on currently visible menus. Collaborative similarity uses cosine overlap of buyer sets times n/(n+4) for n common diners. Each is averaged over the positive history, with self-links omitted. Popularity is normalized log buyer count. The server score combines 0.57 repeat, 0.20 ingredients, 0.32 collaborative and 0.10 popularity, minus 0.80 negative feedback. These are hand-set weights. They do not sum to a probability.
5. The largest page-local bonus wins per kitchen. Opening adds 0.015, opening with a search adds 0.04 and increasing a basket adds 0.08. A low rating suppresses these bonuses. Exposure alone adds zero. The page forgets the flags on reload. These signals are separate from the existing recent-search list. There is no cross-session click training.

## Tests with one hidden next order

Each market has an explicit cutoff before the targets. Distance order is shuffled independently. Every method sees the same candidates. We compare the server ranking before temporary page bonuses. No model is trained on test targets. The simulation assumes equal segment sizes and uniform exposure. Real marketplaces violate both assumptions.

| Method | Top-three hit rate across 24 kitchens |
| --- | ---: |
| Distance | 11.98% |
| Popularity | 20.83% |
| Repeat | 27.53% |
| Ingredients | 22.36% |
| Shared buyers | 17.05% |
| Hybrid | 30.69% |

The hybrid gain over repeat is 3.16 percentage points. The 95% percentile bootstrap interval is 1.91 to 4.41 points across 48 independent markets. There is one positive per person, so precision at three equals one third of recall at three. The hybrid's first choice hit 11.11%, mean reciprocal rank was 0.268, and the first three averaged 2.11 cuisine groups. The shared-buyer method alone excludes self-links. The blended gain cannot be attributed to that term alone.

In the three-kitchen stress test, repeat edged out the hybrid for loyal customers (67.1% versus 66.5% first-choice hits). In the deliberate switch group, nearest achieved 33.8%, popularity 25.1% and hybrid 4.8%. A sort control is a useful way to express a change of intent.

## Rider selection and ETA

An advisory lock covers one assignment transaction. The queue takes the oldest unlocked accepted tickets up to the number of free partners. A separate SQL rule excludes busy, silent, offline and stale partners. The solver sees only this batch. It never holds orders to create a larger batch or reassigns working riders for a marginal gain.

Road costs use the midpoint of the directed route estimate. For nearby points we use a short access time. Outside coverage the proxy is 90 seconds plus straight-line metres divided by three. The penalty charges 3 per second of food waiting, 0.35 per second of rider waiting and 0.55 per second of travel. An accuracy allowance and idle rank adjust close calls. A large missing-location penalty prefers located partners when available. With no fixes the idle queue wins. This may disadvantage riders who decline GPS. There is no measured fairness guarantee.

The rectangular Hungarian solver minimizes the stated cost in O(jobs² × riders) time. That does not prove the costs predict actual outcomes. We cache routing trees for fixed destinations and reuse each rider-to-kitchen calculation within a batch. The real demo has two partners. The six-partner scenario is offline only.

| Simulated seconds per order | Nearest | Batch |
| --- | ---: | ---: |
| Two riders, total duration | 1188.1 | 1167.7 |
| Six riders, total duration | 1149.6 | 1082.6 |
| Both groups pooled, food waiting | 348.3 | 293.0 |
| Both groups pooled, rider waiting | 79.2 | 63.5 |

These are full-prep forecasts from the first simulator. Its road times partly depend on our routing engine. The pre-pickup estimate uses the longer of approach and remaining kitchen time, then adds 90 seconds and the onward leg. Mean absolute error was 120.8 seconds versus 265.7 for adding everything sequentially. The standard range covered 96.87% of 2,043 simulated located orders at a mean width of 626.7 seconds. This excludes missing fixes and does not validate the wider fallback ranges.

## Sensitivity to unreliable clocks

An independent grid generated travel times without calling the route model. A second seed tested 800 paired batches per condition. Values are seconds per order relative to nearest. Negative means faster.

| Condition | Full preparation slack | Half preparation slack |
| --- | ---: | ---: |
| Both fixes | -4.1 | -5.7 |
| One fix | -20.1 | -24.6 |
| No fixes | 0 | 0 |
| Reversed preparation forecasts | +15.4 | +8.8 |

The new dispatch rule halves available slack only for automated prep estimates with fewer than three examples. This keeps measured or staff-entered estimates intact. The customer ETA still uses the complete preparation duration. With both fixes the conservative policy's 95% interval spans zero (-12.1 to +0.9 seconds). With reversed preparation forecasts it remains worse (+2.8 to +15.0 seconds). The intervals compare each policy with nearest, not with each other. The half-slack rule is a mitigation chosen after the first stress test and needs external validation.

## Reproduce from the study root

Run each command separately. The simulation commands regenerate the adjacent JSON files. The Docker checks launch disposable shops on loopback ports 28711 to 28713 and should run one at a time. The browser test additionally needs Edge and Playwright available to Node.

```powershell
python -m tests.unit.check_signals
python -m tests.unit.check_rank
python -m tests.unit.check_solver
python -m tests.unit.check_eta
python -m benchmarks.experiment
python -m benchmarks.stress
python -m benchmarks.robustness
python -m tools.cluster build
python -m tests.integration.check_peers
python -m tests.integration.check_riders
python -m tests.integration.load
$env:CHECK_HOME='1'
python -m tests.browser.check_docker_browser
```

[Benchmark data](../benchmarks/results/results.json) · [Independent stress test](../benchmarks/results/stress.json) · [Conservative policy](results/validation.json)
