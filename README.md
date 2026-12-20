# Reverse-Engineering-Zomato

## Tiffin Lane | An independent food delivery systems study

Follow one order from checkout through the kitchen to a rider. Three role-specific apps share a PostgreSQL-backed shop, live updates and a Redis menu cache. This educational project contains original implementation code and fictional data. It has no affiliation with Zomato.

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
