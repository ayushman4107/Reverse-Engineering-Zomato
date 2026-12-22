# Tiffin Lane on Android

Use this with the extracted Tiffin-Lane-Shared download. Each APK opens a separate WebView for its own role. The PC serves the app and keeps the data. The APKs need the shared shop and USB connection throughout the demonstration. They do not use the separate two-server lab.

| Phone | App | Local port |
| --- | --- | --- |
| Buyer | Tiffin-Customer.apk | 8711 |
| Restaurant | Tiffin-Kitchen.apk | 8712 |
| Delivery | Tiffin-Rider.apk | 8713 |

## First run

1. Start Docker Desktop on the Windows PC. Extract the entire ZIP, then run **Start Shared.cmd**. Leave the PC awake. The existing workspace already includes Android platform-tools. On a different PC install Python 3.12 and put the Android platform-tools folder inside the extracted shop or on PATH.
2. Use Android 8 or later with a current Android System WebView. On your test phone enable USB debugging, connect a data cable and authorize the trusted PC.
3. Run **Install Android.cmd**. Select the device, role and **Install this APK and open**. Approve installation on the phone if requested. Repeat for each role. One phone can run all three apps but switching apps can pause rider contact. Three devices or two desktop browsers plus one rider phone are preferable.
4. Register with fictional details. Use **Staff Codes.cmd** for the unused Bowl House and Partner 1 invitations. If an invitation was already used, sign in with that role's existing account.
5. Keep the rider screen visible. GPS is optional. Only the rider can request location. The bundled road map covers a small Delhi demonstration area. Outside it, test the handoff without location. Do not drive while testing.

## A five-minute walkthrough

| Action | Check |
| --- | --- |
| Rider goes online. Customer selects Square and opens Bowl House. | The kitchen has no new ticket yet. |
| Customer chooses Hot, adds a side, and reviews the price. | Both items are visible. LANE30 waives delivery if food totals at least 250 rupees. |
| Customer selects Meet outside and places one simulated order. | Compare the ticket reference on the kitchen and customer screens. |
| Kitchen chooses 15 minutes and accepts. | The customer sees the estimate. An available rider receives the pickup. |
| Rider records arrival and kitchen marks ready. | Confirm pickup becomes available once both steps have happened. |
| Rider collects, checks the note and confirms delivery. | The customer can rate the meal. Check recent deliveries in the kitchen and rider history. |

## Tracking at home

After placing an order, open **Orders** in Customer and tap **Simulate delivery · 60 s**. This runs on the phone without GPS or a signed-in rider. Tap **Exit simulation** to return to the actual order. See the [tracking guide](../docs/Shared.md#delivery-map-and-estimated-arrival).

## Reconnecting and cleanup

Use **Install Android.cmd** and **Open already installed app** after reconnecting USB. If install fails due to a different signing certificate, use the previous APK or explicitly uninstall that test app before replacing it. Uninstalling clears the app's local data. These local builds use a disposable signing key and cannot update a build made with a different key. The helper will not uninstall an app or replace another port mapping.

Stop the shared service with **Stop Shared.cmd** when finished. Disconnect the cables, disable USB debugging and revoke the computer's authorization on the phones. Use simulated payments only. No payment credentials are needed.
