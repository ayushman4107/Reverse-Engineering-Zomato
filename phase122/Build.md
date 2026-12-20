# Building the Android demo

The APKs are thin WebView clients. The PC supplies the live UI, orders and storage. Only the delivery role requests foreground location. Use test data on a trusted PC.

## Portable SDK build

Install Python 3.12 and JDK 17 on PATH. Set ANDROID_HOME to the Android SDK. Install the platform and build tools, then run from the repository root.

```sh
sdkmanager "platforms;android-35" "build-tools;35.0.0"
python phase122/sdk.py
python phase122/check.py
```

The script compiles Lane.java, emits DEX, creates three package manifests, aligns the resources and verifies each signature. A temporary key signs all three apps. Each rebuild replaces Android-demo with a new signing identity. Back up any previous APKs first. Android may require you to uninstall an earlier build, which removes local application data. The APKs in Git are demo builds, not Play Store releases.

## Original workstation build

The initial binaries were compiled using phase122/build.py on Windows with Docker, Temurin 21 and external build inputs. TIFFIN_TOOLS points at a directory with android-compile.jar (Robolectric android-all 6.0.1_r3-robolectric-r1), aapt2.exe and jadx/lib/jadx-1.5.7-all.jar for D8 and the signing library. The SDK route above avoids those local tools. Neither method uses Zomato APKs or source.

The offline check verifies the ZIP, DEX header, resource alignment, file hashes and mocked ADB behaviour. A physical phone test remains necessary.
