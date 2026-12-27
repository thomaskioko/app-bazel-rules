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
