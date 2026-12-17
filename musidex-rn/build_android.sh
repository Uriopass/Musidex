#!/bin/bash
# Builds the signed Android App Bundle for Google Play.
# Needs android/app/release.keystore and MYAPP_UPLOAD_STORE_PASSWORD in the environment.
# Bump versionCode/versionName in android/app/build.gradle before each upload.
set -e
cd "$(dirname "$0")"

export JAVA_HOME=$(/usr/libexec/java_home -v 21)
export ANDROID_HOME=${ANDROID_HOME:-$HOME/Library/Android/sdk}

if [ -z "$MYAPP_UPLOAD_STORE_PASSWORD" ]; then
    read -r -s -p "Upload keystore password: " MYAPP_UPLOAD_STORE_PASSWORD
    echo
    export MYAPP_UPLOAD_STORE_PASSWORD
fi

# The React Native Gradle plugin bundles the JS (Hermes bytecode) itself; a stale
# src/main/assets/index.android.bundle from older build scripts would ship old code.
if [ -f android/app/src/main/assets/index.android.bundle ]; then
    echo "remove android/app/src/main/assets/index.android.bundle first (stale manual bundle)" >&2
    exit 1
fi

(cd android && ./gradlew bundleRelease)
echo "built android/app/build/outputs/bundle/release/app-release.aab"
grep -E "versionCode|versionName" android/app/build.gradle
