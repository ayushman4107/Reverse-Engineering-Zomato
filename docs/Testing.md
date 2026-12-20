# Walk one ticket through the shop

Use Python 3.12, Docker Desktop running Linux containers and a recent Git client with SHA-256 repository support. The default launch stays on loopback. Run the following from the checkout root.

```powershell
python -m tools.start
python -m tools.cluster codes
```

Keep registration codes local. Use fictional accounts and unique test passwords. Open [Customer](http://127.0.0.1:8711), [Kitchen](http://127.0.0.1:8712) and [Rider](http://127.0.0.1:8713) in separate windows. Register a buyer, Bowl House staff and Partner 1. For real devices use [Android setup](../android/Quickstart.md).

## Three-minute demonstration

| Action | Expected observation |
| --- | --- |
| Select Square, open Bowl House and customize a bowl. | The kitchen receives nothing until checkout. |
| Review the bill, select Meet outside and place one simulated order. | Match the reference on the customer and restaurant screens. The kitchen shows food value. The buyer total can include delivery. |
| Accept with 15 minutes of prep while both partners are offline. | Buyer sees the preparation estimate and waits for assignment. |
| Take Partner 1 online and record arrival. | The partner sees the pickup. Arrival alone cannot authorize collection until food is ready. |
| Mark ready, collect and confirm delivery. | Only the assigned partner can finish the trip. The customer can rate the meal. |
| Switch between For you and Popular. | The personal sort can use the rating. The popularity signal needs three other qualifying buyers. |

## Additional checks

- [ ] Cancel before acceptance and compare stock before and after. Repeat after cooking begins. Only the unprepared portion returns.
- [ ] With both partners online, release a pickup and check that the next rider must record arrival again.
- [ ] Deny location permission, finish one handoff and confirm that manual steps remain available.
- [ ] With permission granted, check that the buyer sees no pickup coordinates. After collection verify tracking, then stop sharing. The street map only covers the limited study area.
- [ ] On Android disconnect USB, reconnect, restore ADB forwarding and retry. Confirm that the existing ticket survives.
- [ ] Record device model, Android and WebView versions and observed failures. Do not share credentials, registration codes or exact private GPS positions.

Stop with **Stop Shared.cmd** or run `python -m tools.cluster down`. The shop volumes remain available for the next session.

## Automated reproduction

Run one Docker exercise at a time. The isolated shops bind ports 28711 to 28713. Each test tears down its own disposable volumes. Run the browser exercise on Windows with Edge, Node and Playwright accessible to Node.

```powershell
python -m android.check
python -m tests.unit.check_layout
python -m tests.integration.check_accounts
python -m tests.integration.check_roles
python -m tools.cluster build
python -m tests.integration.reconcile
python -m tests.integration.recovery
python -m tests.integration.handoff_race
python -m tests.integration.check_peers
python -m tests.integration.check_riders
python -m tests.integration.load
$env:CHECK_HOME='1'
python -m tests.browser.check_docker_browser
```

See [the benchmark guide](../benchmarks/Study.md) for engine tests and [Android build instructions](../android/Build.md) for independent compilation. The presentation captures come from synthetic accounts. Browser checks cannot verify Android hardware.
