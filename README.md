# App Bazel Rules

Build Kotlin Multiplatform frameworks, Android libraries and Swift packages with the same conventions across apps.
This repository owns the macros, their fixture builds and the tools that generate BUILD files.
[rules_kmp](https://github.com/thomaskioko/rules_kmp) owns the compiler and toolchains.

## Development

Install Bazelisk and a JDK. The workspace pins Bazel in `.bazelversion` and uses Java 21.
The first build downloads its dependencies. Run the workspace checks from the repository root.

```sh
bazel mod deps --config=ci
bazel test --config=ci //:compiler_test
```

The root sets the Kotlin version and checksums. The generator compares Gradle to the literal
`kotlin.release` version in the app root. The rules supply the language level and compiler flags. Every consuming root also needs the fork
override because Bazel ignores overrides in dependencies. Keep the development release
tag private to the root with `dev_dependency = True`.

## Releases

The rules and generators ship together in a versioned GitHub release archive with a SHA-256
checksum. Copy the module pin from the [release notes](https://github.com/thomaskioko/app-bazel-rules/releases).
See the [changelog](CHANGELOG.md) and [patch release guide](RELEASING.md). The compiler fork has its own release cycle.

## Kotlin and code generation

Load `kmp_module` and `kmp_framework` from `@app_bazel_rules//bazel/rules/kmp:defs.bzl`.
The application root owns the Maven lock and the compiler plugin targets. Override
`metro_plugin` and `serialization_plugin` when these live outside `//bazel/rules/plugins`.
Load the `build_config` repository rule from `@app_bazel_rules//bazel/rules/codegen:build_config.bzl`.
Pass secret names only. Values come from the local properties file or the environment.

The fixtures use their own development dependencies. Run these checks on an Apple silicon Mac with Xcode.

```sh
bazel run --config=ci @maven//:pin_check
BAZEL_RULES_FIXTURE_SECRET=fake-fixture-secret-7f3a9c bazel test --config=ci //bazel/rules/...
```

After changing the fixture dependencies, run `bazel run @maven//:pin` and `bazel mod deps`.

## Swift packages

Load `swift_package_library`, `swift_package_test` and `swift_package_test_bundle` from
`@app_bazel_rules//bazel/rules/swift:defs.bzl`. The test macros use the application's
`//ios:test_runner` by default. Pass `runner` to select another `ios_xctestrun_runner`.
The Swift fixture imports the sample Kotlin framework and checks resource bundles,
snapshot data and the combined test bundle without an application checkout.

## Generate BUILD files in an app

Keep the project paths and framework labels in the app's `bazel/app.json`.

```json
{
  "root_projects": [":shared"],
  "swift": {
    "packages": "ios/Packages",
    "stand_in_name": "AppDependencies",
    "frameworks": {"Shared": "//ios:Shared"}
  }
}
```

Add a Swift `scheme` path and `snapshot_bundle` name for a snapshot suite. Use `runner`
to override the default test runner. Enable `sentry` to generate the Sentry archive pin.
Each generator reads only its own settings. Use `--root-project` once per Gradle root
to override the list. Keep the app's plugin declarations in `bazel/rules/plugins/BUILD.bazel`.
The generated files load local forwarding files at `//bazel/rules/kmp:defs.bzl`,
`//bazel/rules/swift:defs.bzl` and `//bazel/rules/codegen:build_config.bzl`.

From the app checkout, point `RULES` at the unpacked release or a local clone.

```sh
./gradlew -I "$RULES/bazel/tools/export_gradle_model.init.gradle" bazelModel \
  -Papp.enableIos=true -Papp.debugOnly=false -Dorg.gradle.isolated-projects=false \
  --no-configuration-cache --console=plain
python3 "$RULES/bazel/tools/generate_build_files.py" --check
python3 "$RULES/bazel/tools/generate_swift_build_files.py" --check
```

Omit `--check` to write the files. Use `--resolve` on macOS to refresh Swift pins.
Run `bazel test --config=ci //bazel/tools/...` in this repository for generator tests.
Run `python3 -B bazel/tools/export_gradle_model_test.py` for the Gradle integration test.

## Android

The Android build uses Java 21, platform 37.0 and build tools 36.1.0.
Set `ANDROID_HOME`. The root selects the Android SDK and Go toolchain as shown
in [MODULE.bazel](MODULE.bazel) and supplies the `android` configuration from
[.bazelrc](.bazelrc). Run the standalone tests or build the fixture from the archive.

```sh
bazel test --config=ci --config=android //bazel/android/tests:all
python3 -B scripts/test_consumer.py --android
```

Load `ANDROID_JAR` and `android_benchmark_apk` from
`@app_bazel_rules//bazel/rules/android:defs.bzl`.
Use `android_maven = use_repo_rule("@app_bazel_rules//bazel/tools:android_maven.bzl", "android_maven")`
in the root. Pass the benchmark and application locks separately to `android_maven`
as `@android_maven` and `@android_app_maven`. The app owns both classpaths.

The generated Android targets load the Android rules, Kotlin language level and
Moko generator directly from `@app_bazel_rules`. Use the module name shown in the
release notes. Regenerate the app, benchmark and shared Kotlin files before removing
the Android forwarding labels from a v0.0.2 checkout.

For Android profiles, copy the two archive overrides from the release notes into
the root `MODULE.bazel`. Replace the existing Kotlin fork override and any Android
rules override. Bazel accepts local patch labels only from the root, so each release
provides pinned patch URLs and checksums. This enables Compose file inputs, the
app's full Metro classpath and workers for resource processing and AAR extraction.
Keep `bazel_dep`, the compiler checksums and SDK configuration in the app.

Add an `android` object to `bazel/app.json` and list the test-tags project in
`root_projects` so the Kotlin generator produces its Android library.

```json
{
  "android": {
    "test_tags_project": ":shared:ids",
    "app_config_project": ":shared:config",
    "module_prefix": "sample",
    "namespace_prefix": "com.example.sample",
    "profile_resources": {":app": ["res/drawable/launcher.xml"]},
    "version_name_suffix": "-debug"
  }
}
```

From the app root, set `RULES` to the extracted release. These commands use the
`:benchmark` test variant and `:app` non-minified release model.

```sh
./gradlew -I "$RULES/bazel/tools/export_android_benchmark_model.init.gradle" :benchmark:bazelBenchmarkModel \
  -Papp.debugOnly=false -Dorg.gradle.isolated-projects=false --no-configuration-cache --console=plain
./gradlew -I "$RULES/bazel/tools/export_android_app_model.init.gradle" :app:bazelAndroidAppModel \
  -Papp.debugOnly=false -Dorg.gradle.isolated-projects=false --no-configuration-cache --console=plain
python3 "$RULES/bazel/tools/generate_android_benchmark.py" --check
python3 "$RULES/bazel/tools/generate_android_app.py" --check --report
bazel build --config=android //bazel/android/app:dependencies //benchmark:benchmark
python3 "$RULES/bazel/tools/check_android_codegen.py" --generate
```

The full profile app is an integration target for consumers following this layout.
The consumer owns `version.txt`, `compose-stability.conf`, its profile manifest and
BuildConfig. The archive test checks plugin inputs and dependency jars, then
builds an instrumentation APK with a local AAR through the worker strategy.
