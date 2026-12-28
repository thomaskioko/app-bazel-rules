# Changelog

## v0.0.3

### Upgrade

- Android profile builds can use the two archive overrides in the release notes. Replace the existing Kotlin fork and Android overrides, regenerate the Kotlin and Android targets, then remove local patches and Android forwarding labels. [#8](https://github.com/thomaskioko/app-bazel-rules/pull/8)

### Fixed

- Reuse resource processors and AAR extractors between Android actions. Standalone extraction still works when workers are disabled.
- Pass Compose stability files to the compiler and preserve the full dependency jars for applications using Metro.

## v0.0.2

### Added

- Build a self-instrumenting benchmark APK with `android_benchmark_apk` and import Gradle-selected AARs and JARs with `android_maven`.
- Export benchmark and app models and generate the Android library graph. Compare KSP, Moko strings and plurals against Gradle.
- Configure the shared test-tags project and Android resource paths in `bazel/app.json`. Existing Apple projects can keep their current settings.

### Compatibility

The Android fixture uses platform 37.0, build tools 36.1.0 and Java 21.
The full profile app still needs the consumer's Compose compiler inputs patch.
[#7](https://github.com/thomaskioko/app-bazel-rules/pull/7) · [Android setup](https://github.com/thomaskioko/app-bazel-rules/tree/v0.0.2#android) · [Full changes](https://github.com/thomaskioko/app-bazel-rules/compare/v0.0.1...v0.0.2)

## v0.0.1

### Added

- Build Kotlin Multiplatform frameworks with Metro, serialization, KSP, SQLDelight, Moko and BuildConfig support. [#2](https://github.com/thomaskioko/app-bazel-rules/pull/2)
- Compile Swift packages and group snapshot tests using your app's runner. [#3](https://github.com/thomaskioko/app-bazel-rules/pull/3)
- Generate BUILD files from Gradle models and Swift manifests. Keep project paths and framework labels in `bazel/app.json`. [#5](https://github.com/thomaskioko/app-bazel-rules/pull/5)

### Compatibility

This first patch targets Bazel 9.3.3, Kotlin 2.5.0 and Apple silicon. Your app still owns the compiler fork override, Maven lock, plugin targets and signed app builds.
