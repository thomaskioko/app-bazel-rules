# App Bazel Rules

Build Kotlin Multiplatform frameworks and Swift packages with the same conventions across apps.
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
