# Changelog

## v0.0.1

### Added

- Build Kotlin Multiplatform frameworks with Metro, serialization, KSP, SQLDelight, Moko and BuildConfig support. [#2](https://github.com/thomaskioko/app-bazel-rules/pull/2)
- Compile Swift packages and group snapshot tests using your app's runner. [#3](https://github.com/thomaskioko/app-bazel-rules/pull/3)
- Generate BUILD files from Gradle models and Swift manifests. Keep project paths and framework labels in `bazel/app.json`. [#5](https://github.com/thomaskioko/app-bazel-rules/pull/5)

### Compatibility

This first patch targets Bazel 9.3.3, Kotlin 2.5.0 and Apple silicon. Your app still owns the compiler fork override, Maven lock, plugin targets and signed app builds.
