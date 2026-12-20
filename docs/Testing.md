# Walk one ticket through the shop

Use Python 3.12, Docker Desktop running Linux containers and a recent Git client with SHA-256 repository support. The default launch stays on loopback. Run the following from the checkout root.

```powershell
python phase76/start.py
python phase75/cluster.py codes
```

Keep registration codes local. Use fictional accounts and unique test passwords. Open [Customer](http://127.0.0.1:8711), [Kitchen](http://127.0.0.1:8712) and [Rider](http://127.0.0.1:8713) in separate windows. Register a buyer, Bowl House staff and Partner 1. For real devices use [Android setup](../Android-Quickstart.md).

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

Stop with **Stop Shared.cmd** or run `python phase75/cluster.py down`. The shop volumes remain available for the next session.

## Automated reproduction

Run one Docker exercise at a time. The isolated shops bind ports 28711 to 28713. Each test tears down its own disposable volumes. Run the browser exercise on Windows with Edge, Node and Playwright accessible to Node.

```powershell
python phase122/check.py
python phase75/cluster.py build
python phase140/reconcile.py
python phase94/recovery.py
python phase95/handoff_race.py
python phase135/check_peers.py
python phase137/check_riders.py
python phase93/load.py
$env:CHECK_HOME='1'
python phase77/check_docker_browser.py
```

See [the benchmark guide](../phase137/Study.md) for engine tests and [Android build instructions](../phase122/Build.md) for independent compilation. The presentation captures come from synthetic accounts. Browser checks cannot verify Android hardware.
