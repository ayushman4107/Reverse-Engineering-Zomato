# Android study build

The APKs load the original Tiffin Lane interfaces from the PC. No part of a Zomato APK is a build input. The ordinary shared release includes the three compiled APKs. The research archive contains sources only.

## Local prerequisites

Use Python 3.12, Docker Desktop with the eclipse-temurin:21-jdk-alpine image and these build inputs under tools02. The original workspace already has them.

* android-compile.jar is the compile-time Android API archive org.robolectric:android-all:6.0.1_r3-robolectric-r1 from Maven Central. The build checks its SHA-256.
* aapt2.exe is the Windows resource compiler from the prebuilt/windows directory in the local Apktool JAR.
* jadx/lib/jadx-1.5.7-all.jar supplies D8 and the Android signing and verification library. Only the Lane application classes are compiled into the app.

Run `python phase122/build.py` to produce a new set with a fresh temporary test key. Run `python phase122/check.py` for static and mocked USB checks, then `python phase77/package_shared.py` to include the APKs in the shared download. Rebuilding invalidates signature compatibility with the earlier set. Preserve the existing ZIP if phones are using it.

## Boundaries

The Java activity restricts requests to its assigned local HTTP origin and disables file and content access. Its package name selects the port. The server still checks the user's role. The launch activity accepts no URL from the caller. Only the rider package requests foreground location when sharing starts. USB forwarding is required. Use test accounts and a trusted PC.

Static checks verify APK signatures, role labels, package identities, launcher declarations and the rider-only location permission. Mocked commands verify role selection and handling of occupied ports. They cannot establish Android WebView rendering, permission prompts, background behavior or successful GPS updates on real hardware.
