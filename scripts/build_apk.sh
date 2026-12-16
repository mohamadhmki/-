#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MOBILE="$ROOT/mobile"

if ! command -v flutter >/dev/null 2>&1; then
  echo "Flutter SDK is required. Install Flutter and Android SDK, then retry." >&2
  exit 127
fi

if [[ ! -d "$MOBILE/android" ]]; then
  temp_dir="$(mktemp -d)"
  trap 'rm -rf "$temp_dir"' EXIT
  flutter create --platforms=android --project-name=ai_video_studio \
    --org=com.aivideostudio "$temp_dir/project"
  cp -R "$temp_dir/project/android" "$MOBILE/android"
fi

# Current Android plugins require API 36 even if Flutter's generated template
# defaults to an older compile SDK.
if [[ -f "$MOBILE/android/app/build.gradle.kts" ]]; then
  sed -i 's/compileSdk *= *flutter\.compileSdkVersion/compileSdk = 36/' \
    "$MOBILE/android/app/build.gradle.kts"
elif [[ -f "$MOBILE/android/app/build.gradle" ]]; then
  sed -i 's/compileSdkVersion *flutter\.compileSdkVersion/compileSdkVersion 36/' \
    "$MOBILE/android/app/build.gradle"
  sed -i 's/compileSdk *= *flutter\.compileSdkVersion/compileSdk 36/' \
    "$MOBILE/android/app/build.gradle"
fi

cd "$MOBILE"
flutter pub get
flutter analyze --no-fatal-infos
flutter build apk --release
echo "APK: $MOBILE/build/app/outputs/flutter-apk/app-release.apk"
