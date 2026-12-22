# Tiffin Lane

**One rider is free. The oldest meal is still cooking. A newer meal is ready. Which should go first?**

I built three Android apps to study how a food delivery system handles one order from checkout to handover. Then I found a scheduling problem in my own implementation. With only one rider available, the query selects the oldest ticket before the matching algorithm sees the ready meal.

[Watch the narrated Android demo (MP4, 1:54)](https://github.com/ayushman4107/Reverse-Engineering-Zomato/raw/refs/heads/main/docs/Tiffin-Lane-demo.mp4) · [Word report](docs/Tiffin-Lane.docx) · [Experiment and data](benchmarks/Dispatch.md) · [Testing guide](docs/Testing.md)

## Could a rider deliver a meal during the wait?

![Two schedules with the same rider and kitchen. In this worked example, B arrives 34.5 minutes sooner while A arrives at the same time.](docs/images/dispatch-comparison.png)

In a separate simulation of **10,000 order pairs**, I sent the ready meal first only when the rider could return before the older meal's earliest expected finish. With preparation errors bounded at five minutes and travel errors at 25%, this saved **5.66 minutes per order** on average versus oldest first. No older orders were delayed within those bounds. Always choosing the ready meal saved more time but delayed 4,674 older orders.

When the error bounds doubled, 131 older orders were delayed under the protected return rule. When a second rider arrived after three minutes under the original bounds, the mean saving fell to 25 seconds per order.

**Open question for delivery platforms:** How do you decide when to reserve a rider and when to use the waiting time for another trip?

This independent IIIT Pune project draws on [observations of the Zomato Android app](docs/Evidence.md). All dispatch results describe Tiffin Lane. Zomato's production policy is unknown. The alternative rule runs in the simulator only.

## Three apps, one shared shop

![Customer, kitchen and rider apps connect to the Python service, backed by PostgreSQL and Redis](docs/images/architecture.png)

[Architecture walkthrough](docs/Architecture.md) · [Ranking and ETA benchmarks](benchmarks/Study.md) · [Download the demo locally](docs/Tiffin-Lane-demo.mp4)

### Start on Windows

Install Python 3.12 and Docker Desktop in Linux container mode. Run **Start Shared.cmd** or use the following from the project root.

```powershell
python -m tools.start
```

| App | Browser on the host | Android 8+ demo |
| --- | --- | --- |
| Customer | [8711](http://127.0.0.1:8711/) | [Customer APK](android/apks/Tiffin-Customer.apk) |
| Restaurant | [8712](http://127.0.0.1:8712/) | [Kitchen APK](android/apks/Tiffin-Kitchen.apk) |
| Partner | [8713](http://127.0.0.1:8713/) | [Rider APK](android/apks/Tiffin-Rider.apk) |

Use **Staff Codes.cmd** locally for the first staff registrations. Use invented details only. The signed APKs load their own role in a WebView and require the running shop and USB forwarding. Signing keys are temporary. Android can reject an update over a previous build signed by a different key.

[Shared shop guide](docs/Shared.md) · [USB setup](android/Quickstart.md) · [Map attribution](apps/customer/map/Attribution.md)

### One ticket across three roles

![Bowl House receives the order shown in the rider and customer screens](docs/images/kitchen.png)

1. A customer reviews a quote. PostgreSQL checks ownership, prices and stock at purchase. Redis only accelerates menu reads.
2. The kitchen receives a change hint and reads its current queue. Acceptance starts a preparation clock. A rider can join later.
3. The matching service compares travel time, food delay and rider waiting. Collection requires both kitchen readiness and arrival by the assigned rider.
4. The customer can open Orders and tap **Simulate delivery** during an active order. Live location requires the rider to opt in after going online and keep the app visible. The customer sees it after pickup. Completion closes the trip and enables a rating.

### What the tests established

| Experiment | Observed result | Interpretation |
| --- | --- | --- |
| 64 concurrent buyers | 64 of 80 portions sold, then 17 of 17 with Redis stopped | No oversell in the two controlled runs |
| Cancellation and refusal | Three charges, three refunds and two portions restored | Prepared food stays consumed |
| Competing rider actions | Twelve races, twelve deliveries | A release invalidated prior pickup authority |
| Ranking across 24 simulated restaurants | 30.69% top-three hit rate against 27.53% for repeats | The hybrid still struggled after sudden changes in preference |
| Batch assignment | Optimal cost on 500 small test tables | Bad kitchen timing can still produce worse trips |

### Repository layout

| Directory | Responsibility |
| --- | --- |
| [apps](apps) | Customer, restaurant and rider interfaces, login and shared browser code |
| [backend](backend) | Role checks, checkout, payments, orders, ranking, dispatch, tracking and events |
| [database](database) | SQLite bootstrap migrations and PostgreSQL schema, triggers and rules |
| [infrastructure](infrastructure) | Docker image, Compose services, isolated scaling lab and Nginx configuration |
| [android](android) | Java client, signed APKs, build scripts and USB setup |
| [tools](tools) | Local service and device launchers |
| [tests](tests) | Unit, integration and browser exercises |
| [benchmarks](benchmarks) | Repeatable simulations, results and interpretation |
| [dashboard](dashboard) | Optional two-server demonstration |
| [docs](docs) | Architecture, evidence, testing and public Word report |

### Source guide

The repository groups each role, backend domain and test suite by its responsibility.

| Area | Source |
| --- | --- |
| Web apps and permissions | [Customer](apps/customer/customer.html), [restaurant](apps/restaurant/restaurant.html), [rider](apps/rider/rider.html), [access checks](backend/auth/accounts.py) |
| Backend and data | [Service](backend/service.py), [schema](database/postgres/commerce.sql), [transaction adapter](backend/storage/commerce.py), [events](backend/events/relay.py) |
| Decision engines | [Ranking](backend/recommendations/ranking.py), [matching](backend/dispatch/allocation.py), [arrival windows](backend/tracking/arrival_window.py) |
| Android | [Source](android/Lane.java), [SDK build](android/Build.md), [checksums](android/apks/hashes.json) |
| Delivery | [Automated checks](.github/workflows/check.yml), [GitHub Releases](https://github.com/ayushman4107/Reverse-Engineering-Zomato/releases) |

**Scope.** Payments, customers and benchmark outcomes are simulated. A physical Android walkthrough covered checkout through rating and the 60-second tracking replay. Live GPS accuracy and USB reconnection still need field tests. The demo uses synthetic English narration generated with [Piper Ryan Medium](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/ryan/medium) and fictional transactions. The reference application's APKs, decoded resources and private research material are excluded. The backend is an original design. Screenshots show fictional transactions. Map data is from [OpenStreetMap contributors](apps/customer/map/Attribution.md).
