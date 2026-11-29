#!/usr/bin/env bash
# Build 217-Cares.apk without Gradle: aapt2 -> javac -> d8 -> zipalign -> apksigner.
set -euo pipefail
cd "$(dirname "$0")"

J="/c/Program Files/Android/Android Studio/jbr/bin"
SDK="${LOCALAPPDATA:-$HOME/AppData/Local}/Android/Sdk"
BT="$SDK/build-tools/34.0.0"
# d8 from build-tools 34 crashes on this JDK; 36 dexes the same classes fine.
D8_BT="$SDK/build-tools/36.0.0"
PLATFORM="$SDK/platforms/android-34/android.jar"

if [ ! -f "$PLATFORM" ]; then
  echo "Android platform jar not found at $PLATFORM" >&2
  exit 1
fi

export PATH="$J:$PATH"
# The .bat wrappers break on "Program Files" paths, so call the jars directly.
JAVA="$J/java.exe"

rm -rf build
mkdir -p build/compiled build/gen build/classes build/dex

echo "== aapt2 compile"
"$BT/aapt2.exe" compile --dir res -o build/compiled/res.zip

echo "== aapt2 link"
"$BT/aapt2.exe" link \
  -o build/base.apk \
  -I "$PLATFORM" \
  --manifest AndroidManifest.xml \
  --java build/gen \
  --auto-add-overlay \
  build/compiled/res.zip

echo "== javac"
mapfile -t SOURCES < <(find src build/gen -name '*.java')
"$J/javac.exe" -source 8 -target 8 -Xlint:-options -classpath "$PLATFORM" \
  -d build/classes "${SOURCES[@]}"

echo "== d8"
mapfile -t CLASSES < <(find build/classes -name '*.class')
"$JAVA" -cp "$D8_BT/lib/d8.jar" com.android.tools.r8.D8 \
  --lib "$PLATFORM" --min-api 21 --output build/dex "${CLASSES[@]}"

echo "== package"
python3 add_dex.py build/base.apk build/dex/classes.dex build/app-unsigned.apk

echo "== zipalign"
"$BT/zipalign.exe" -f -p 4 build/app-unsigned.apk build/app-aligned.apk

echo "== keystore"
if [ ! -f build/debug.keystore ]; then
  "$J/keytool.exe" -genkeypair -keystore build/debug.keystore \
    -storepass android -keypass android -alias androiddebugkey \
    -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=Android Debug,O=Android,C=US" >/dev/null 2>&1
fi

echo "== sign"
"$JAVA" -jar "$BT/lib/apksigner.jar" sign \
  --ks build/debug.keystore \
  --ks-pass pass:android \
  --key-pass pass:android \
  --ks-key-alias androiddebugkey \
  --out ../217-Cares.apk \
  build/app-aligned.apk

echo "== verify"
"$JAVA" -jar "$BT/lib/apksigner.jar" verify --print-certs ../217-Cares.apk | head -4
ls -lh ../217-Cares.apk
