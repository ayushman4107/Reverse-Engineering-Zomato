## Tiffin Lane 1.1.0

The source now follows the three applications and backend responsibilities. Python packages replace the numbered import paths. Database migrations, Docker configuration, tests, benchmark results and the Android build have dedicated directories.

Download the source archive, extract it to a new folder and run Start Shared.cmd on Windows with Python 3.12 and Docker Desktop. Existing Docker shop volumes and the three local ports are preserved. Stop the previous shop before switching. No data reset is required.

The APKs require Android 8 or later and USB forwarding to the running PC. These binaries have a new temporary signing key. Android may require removal of an older demo APK first, which clears its local app data. Read android/Quickstart.md before installing.

The app uses synthetic payments and a limited map. Browser and simulated device checks do not replace a physical Android walkthrough.
