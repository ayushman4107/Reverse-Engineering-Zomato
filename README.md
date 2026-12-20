# Reverse-Engineering-Zomato

## Tiffin Lane | An independent food delivery systems study

Follow one order from checkout through the kitchen to a rider. Three role-specific apps share a PostgreSQL-backed shop, live updates and a Redis menu cache. This educational project contains original implementation code and fictional data. It has no affiliation with Zomato.

<p align="center">
  <img src="docs/images/home-390.png" height="370" alt="Customer restaurant discovery">
  <img src="docs/images/rider-trip.png" height="370" alt="Partner delivery screen">
  <img src="docs/images/tracking.png" height="370" alt="Customer tracking view">
</p>

[System design](docs/Architecture.md) · [Study evidence](docs/Evidence.md) · [Word report](docs/Tiffin-Lane.docx) · [Benchmarks](phase137/Study.md) · [Test walkthrough](docs/Testing.md)

### Start on Windows

Install Python 3.12 and Docker Desktop in Linux container mode. Run **Start Shared.cmd** or use the following from the project root.

```powershell
python phase76/start.py
```

| App | Browser on the host | Android 8+ demo |
| --- | --- | --- |
| Customer | [8711](http://127.0.0.1:8711/) | [Customer APK](Android-demo/Tiffin-Customer.apk) |
| Restaurant | [8712](http://127.0.0.1:8712/) | [Kitchen APK](Android-demo/Tiffin-Kitchen.apk) |
| Partner | [8713](http://127.0.0.1:8713/) | [Rider APK](Android-demo/Tiffin-Rider.apk) |

Use **Staff Codes.cmd** locally for the first staff registrations. Use invented details only. The signed APKs load their own role in a WebView and require the running shop and USB forwarding. Signing keys are temporary. Android can reject an update over a previous build signed by a different key.

[Shared shop guide](Shared.md) · [USB setup](Android-Quickstart.md) · [Map attribution](phase86/Attribution.md)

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

### Source guide

The numbered directories retain the original experiment references used in the study. Start with these entry points.

| Area | Source |
| --- | --- |
| Web apps and permissions | [Customer](phase66/customer.html), [restaurant](phase65/restaurant.html), [rider](phase65/rider.html), [access checks](phase70/accounts.py) |
| Backend and data | [Service](phase75/service.py), [schema](phase78/commerce.sql), [transaction adapter](phase78/commerce.py), [events](phase90/relay.py) |
| Decision engines | [Ranking](phase131/ranking.py), [matching](phase132/allocation.py), [arrival windows](phase133/arrival_window.py) |
| Android | [Source](phase122/Lane.java), [SDK build](phase122/Build.md), [checksums](Android-demo/hashes.json) |
| Delivery | [Automated checks](.github/workflows/check.yml), [GitHub Releases](https://github.com/ayushman4107/Reverse-Engineering-Zomato/releases) |

**Scope.** Payments, customers and benchmark outcomes are simulated. Physical Android testing remains pending. The reference application's APKs, decoded resources and private research material are excluded. The backend is an original design. Screenshots show fictional transactions. Map data is from [OpenStreetMap contributors](phase86/Attribution.md).
