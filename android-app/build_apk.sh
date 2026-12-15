#!/usr/bin/env bash
# Build a real, signed APK without Gradle/AndroidX (framework-only Java app).
# Requires: JDK 17+, zip, and Android SDK platform android-34 + build-tools 34.0.0.
#   ANDROID_SDK_ROOT may point at the SDK (default /tmp/kilo2/android-sdk, then ~/Android/Sdk).
set -euo pipefail
cd "$(dirname "$0")"

SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
for d in "$SDK" /tmp/kilo2/android-sdk ~/Android/Sdk; do
  [ -n "$d" ] && [ -f "$d/platforms/android-34/android.jar" ] && SDK="$d" && break
done
BT="$SDK/build-tools/34.0.0"
JAR="$SDK/platforms/android-34/android.jar"
echo "SDK=$SDK"
echo "build-tools=$BT"

rm -rf build && mkdir -p build/classes build/dex app/src/main/res

# 1. Compile Java against the framework jar (no dependencies).
find app/src/main/java -name "*.java" > build/sources.txt
javac -source 17 -target 17 -cp "$JAR" -d build/classes @build/sources.txt

# 2. Dex (d8), package resources+manifest (aapt2), align.
"$BT/d8" --lib "$JAR" --min-api 24 --output build/dex $(find build/classes -name "*.class")
"$BT/aapt2" link -o build/unsigned.apk -I "$JAR" \
  --manifest app/src/main/AndroidManifest.xml \
  --min-sdk-version 24 --target-sdk-version 34
(cd build/dex && zip -q ../unsigned.apk classes.dex)
"$BT/zipalign" -f 4 build/unsigned.apk build/aligned.apk

# 3. Debug-sign (own key created once and kept beside this script so rebuilds
#    retain the same signing identity; for sideloading this app only).
[ -f debug.keystore ] || keytool -genkeypair -keystore debug.keystore \
  -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 \
  -storepass android -keypass android -dname "CN=Agent Codebase Debug,O=Workspace,C=XX"
"$BT/apksigner" sign --ks debug.keystore --ks-pass pass:android --key-pass pass:android \
  --out agent-codebase.apk build/aligned.apk
"$BT/apksigner" verify --verbose agent-codebase.apk
"$BT/aapt2" dump badging agent-codebase.apk | head -8
echo "APK built: $(pwd)/agent-codebase.apk"
