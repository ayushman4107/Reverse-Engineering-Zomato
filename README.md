# Reverse-Engineering-Zomato

## Tiffin Lane | An independent food delivery systems study

Follow one order from checkout through the kitchen to a rider. Three role-specific apps share a PostgreSQL-backed shop, live updates and a Redis menu cache. This educational project contains original implementation code and fictional data. It has no affiliation with Zomato.

<p align="center">
  <img src="docs/images/home-390.png" height="370" alt="Customer restaurant discovery">
  <img src="docs/images/rider-trip.png" height="370" alt="Partner delivery screen">
  <img src="docs/images/tracking.png" height="370" alt="Customer tracking view">
</p>

[System design](docs/Architecture.md) · [Study evidence](docs/Evidence.md) · [Word report](docs/Tiffin-Lane.docx) · [Benchmarks](benchmarks/Study.md) · [Test walkthrough](docs/Testing.md)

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
4. The customer can track an opted-in partner after pickup. Completion closes the trip and enables a rating.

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

**Scope.** Payments, customers and benchmark outcomes are simulated. Physical Android testing remains pending. The reference application's APKs, decoded resources and private research material are excluded. The backend is an original design. Screenshots show fictional transactions. Map data is from [OpenStreetMap contributors](apps/customer/map/Attribution.md).
