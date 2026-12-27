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

The root sets the Kotlin version and checksums. Every consuming root also needs the fork
override because Bazel ignores overrides in dependencies. Keep the development release
tag private to the root with `dev_dependency = True`.

## Releases

The rules and generators ship together in a versioned GitHub release archive with a SHA-256
checksum. Consumers pin a published release. The compiler fork has its own release cycle.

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
