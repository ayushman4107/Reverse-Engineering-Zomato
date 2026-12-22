# Tiffin Lane | Shared edition

Use one Windows PC with Docker Desktop in Linux container mode and Python 3.12. Extract the entire folder. The first build downloads the Python and PostgreSQL images and libraries. All devices use that PC. Use the three browser portals or the optional Android WebView builds. The APKs are in the shared download. See the [Android walkthrough](../android/Quickstart.md).

## Choosing a restaurant and following an order

On the customer home screen, open the restaurant sort menu. **For you** combines eligible meals, recent purchases, ratings and actions in this page. **Popular** ignores your own purchases and requires at least three other buyers. Ties favour nearby kitchens. With a fresh database few signals are available. Choose **Nearest first** to return to distance order.

Accept a ticket in the restaurant app and mark a partner online in the delivery app. The oldest eligible tickets are assigned together when several are waiting. A location fix can help estimate pickup time. Without fixes the longest idle partner goes first. With confirmed arrival or a recent fix the customer sees a time-stamped delivery range. The rider map starts after pickup. The map and timing models are for study, with no live traffic.

## Android packages

Run Start Shared.cmd and then Install Android.cmd in the shared download. Each role connects through its own USB port. Connect Android.cmd opens the browser version. The APKs were built and signed locally. A physical device walkthrough is still required.

## Start with USB or browsers on this computer

1. Open Start Shared.cmd once. Wait for the API, PostgreSQL and Redis containers to become healthy. You can close the launch window afterwards. The server stays in Docker.
2. The Windows browser addresses are http://127.0.0.1:8711/ for the customer, http://127.0.0.1:8712/ for the kitchen and http://127.0.0.1:8713/ for the rider. The older local edition uses a different shop. Do not mix editions in an order.
3. To use an Android test device, put Android platform-tools in the extracted folder or on PATH on the PC. Enable USB debugging on a test phone and authorize the trusted PC. Open Connect Android.cmd. Select the phone and role. Repeat for other phones and keep the cables connected. Disable debugging and revoke PC authorization when finished. The helper uses ADB reverse. A phone cannot reach the PC using the loopback address without that forwarding.
4. Register a customer. Open Staff Codes.cmd privately on the PC. Use the Bowl House code to register the restaurant and Partner 1 to register the rider. Use unique test passphrases of at least 12 characters. The codes are single-use and change when the service restarts. There is no reset flow. Use fictional data.
5. Bowl House is open all day in this demo. If the bowl is sold out, add stock in the restaurant menu. Choose Go online on the rider screen. Order a bowl as the customer. When simulated payment succeeds the same order appears in New orders for Bowl House. Accept it. The service automatically matches the ticket to an available partner. If everyone is busy or offline, the order waits. Record arrival as the rider and mark the food ready in the kitchen. Confirm pickup and delivery as the rider. Watch Orders on the customer device.
6. Stop Shared.cmd stops this project's containers and retains data. PostgreSQL stores identities, orders, inventory, carts and simulated payments. The first upgrade imports previous shopping records once. The shop volume retains the original files and device certificate material. Do not start an older release against the upgraded shop. Keep both volumes and the PC's private TiffinLane database password file together. This shop starts separately from earlier demos. No account data is in this archive.

## Reassigning an order

Before pickup, choose Release trip in the rider app and confirm. The rider goes offline and stops sharing GPS. An available replacement can take over. If nobody is free, the ticket stays open until a partner goes online. The replacement must record their own arrival even if the previous rider reached the kitchen. For a demonstration with two partners use the separate Partner 1 and Partner 2 invitations.

A missing GPS fix or closed browser does not release an order. After pickup, the assigned partner remains responsible for delivery. This prototype has no support desk for incidents during transport.

## Shared backend

The service saves order notifications in PostgreSQL alongside order changes. A background worker retries interrupted notifications and combines repeated reminders for the same screen. The worker targets one running API instance. Redis only caches public menus, with a 90 second expiry and a 32 MB memory limit. PostgreSQL checks the actual stock and price. Removing a cache entry cannot remove a purchase. The API waits up to 120 milliseconds per cache operation. When Redis is slow, the next menu reads bypass it for three seconds. If Redis is unavailable, PostgreSQL can still serve a menu.

## Live updates

A live alert tells a screen when to check for changes. The app sends its latest version with that check. The server returns the updated view in the same response, or a short reply when the version is unchanged. The shared edition allows 64 customer streams and 24 streams per staff role. Additional screens check periodically.

All three browser apps use the same service. Live updates use an authenticated connection while a screen is open. If that connection fails, the app checks for changes periodically. Returning to the screen checks the current state. A restart signs users out and pauses new assignments until partners go online. A partner with an unfinished trip can sign back in and complete it. The rider sees the assigned kitchen, item list, order reference and a simulated drop-off area. Payments and drop-offs are simulated.

## Optional foreground location

The rider can tap Share GPS after going online. The browser will request permission. Keep the app visible. Tap Stop sharing to withdraw. Hiding the page requests a stop. The service expires the last fix after at most 45 seconds, including when a device loses connectivity. A partner may remain online without GPS. Delivery partners within the demo area who share a fresh reading are preferred for nearby kitchens. If all readings are missing, partners take turns.

Each new sharing session replaces the previous one. Delayed updates from a stopped session are rejected. The signed-in buyer sees approximate direction and straight-line distance to the fictional drop-off only after pickup and a new reading. The screen checks every six seconds. This can reveal sensitive information even with rounding. Use dedicated test accounts and simulated positions for demonstrations. No background tracking or navigation is provided.

Bowl House is the origin of the fictional grid. By default it is centred at 28.6139, 77.2090 in Delhi. Locations beyond 25 km, more than 100 m of reported uncertainty or at least 30 seconds old are ignored. For a different test area, set CITY_LAT and CITY_LON to decimal coordinates of a public test landmark in the launcher's environment before starting the shared service. Keep this origin stable while orders are active. The other kitchen and destination offsets are fictional. The automated location tests use the default origin.

## Delivery map and estimated arrival

Open **Customer → Orders** after placing an order. The preview shows the kitchen in brown and the fictional destination in red. Select **Simulate delivery · 60 s** for a local replay with a green partner marker. The partner travels to the kitchen for 24 seconds, waits for 4 seconds and travels to the drop-off for 32 seconds. The countdown measures replay time. The actual order and its preparation estimate continue independently. Select **Exit simulation** to return to the order. Reloading ends the replay, as does closing the order.

For a live test, keep the Rider app visible, enable **Share GPS** and view Orders on a separate device after pickup. A fresh in-range reading switches the preview to **Live GPS**. If the location expires or sharing stops, the partner marker disappears and the preview remains. The simulation never sends coordinates to the shop. Drag or use arrow keys to pan, + and - to zoom, and the target to fit the trip. The solid path follows a suggested street route. Dotted lines indicate estimated access gaps and are not walking directions. Motion smooths successive approximate readings. A route change updates the arrival window. Times use assumed speeds without live traffic and are unsuitable for navigation.

Outside the Delhi extract or when using a different city origin, the app falls back to approximate direction and distance. A reading beyond the 25 km demo limit remains unavailable. Data (c) [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). See [attribution and database licence](../apps/customer/map/Attribution.md).

## Optional trusted Wi-Fi

Choose Private Wi-Fi.cmd instead of the USB launcher. Select the Windows Private network connected to the test devices. The launcher binds only the selected private address and prints three HTTPS addresses. Changing mode restarts the service and signs everyone out. No firewall settings are changed. Client isolation or Windows Firewall may prevent access. Use USB if that happens.

The launcher exports Tiffin-Lane-Study.crt and prints its SHA-256 fingerprint. Use a trusted transfer method, verify the fingerprint and trust the certificate only on dedicated test devices. Remove trust after testing. The study certificate lasts 14 days and must be replaced after a host address or certificate change. Do not bypass certificate warnings. Never share the database password, server key or staff codes. No public hosting or real payments are supported.

## Rider contact and kitchen estimates

Keep the rider app visible while on duty. After 90 seconds without a check-in, the service can reassign an order before arrival. Record arrival promptly. Once arrival is recorded, the order stays assigned even if contact drops. Reopen the app to restore contact and go online again after the trip. GPS permission is optional for check-ins.

The preparation estimate runs from acceptance to ready. It is a total duration, separate from travel time. Two background workers update estimates using the latest 30 valid timings per kitchen and portion count. Orders can continue with an older estimate during an outage. Only the forecast service supports multiple replicas. Keep one API service for sessions, GPS and live notifications.

## Optional two-server demonstration

Run `python -m tools.cluster build` then `python -m dashboard.demo` from the extracted directory with Docker Desktop running. Open http://127.0.0.1:28710/ for the engineering dashboard. Its three links open the lab customer, restaurant and rider apps. In a second terminal run `python -m dashboard.demo --codes` to see unused staff invitations. Use fictional accounts. The lab uses a separate shop named tiffin-portfolio. Ctrl+C stops its containers and preserves that shop.

The lab is loopback only. It needs ports 28710 through 28713 and a Docker Compose version supporting !override. Stop the lab before running the automated experiments, which borrow the same ports with fresh databases. The dashboard cannot change order state. Its traffic totals count completed requests to the customer gateway, including assets, rather than orders. The staff apps and GPS still have one owner.
