"""Android settings and self-instrumenting benchmark APKs."""

load("@rules_android//android:rules.bzl", "android_binary")
load("@rules_kmp//kotlin:defs.bzl", "kmp_jvm_library")

visibility("public")

ANDROID_JAR = Label("@androidsdk//:platforms/android-37.0/android.jar")

def instrumentation_manifest_values(custom_package, min_sdk, target_sdk):
    """Return the package and SDK overrides used by the Android manifest merger."""
    if not custom_package:
        fail("The instrumentation package is required")
    if min_sdk < 1 or target_sdk < min_sdk:
        fail("Expected 1 <= min_sdk <= target_sdk")
    return {
        "applicationId": custom_package,
        "minSdkVersion": str(min_sdk),
        "targetSdkVersion": str(target_sdk),
    }

def _benchmark_impl(name, visibility, srcs, custom_package, deps, manifest, min_sdk, target_sdk):
    kmp_jvm_library(
        name = name + "_lib",
        android_jar = ANDROID_JAR,
        srcs = {file: "androidMain" for file in srcs},
        fragments = ["androidMain"],
        module_name = name,
        testonly = True,
        deps = deps,
    )

    # Macrobenchmark instruments its own process. The app under test is installed separately.
    android_binary(
        name = name,
        custom_package = custom_package,
        manifest = manifest,
        manifest_values = instrumentation_manifest_values(custom_package, min_sdk, target_sdk),
        testonly = True,
        visibility = visibility,
        # Android collects AAR resources and manifests through Android dependencies.
        # The dex aspect also needs an explicit edge to the Kotlin runtime.
        deps = [":" + name + "_lib", "@rules_kmp//kotlin/toolchains:compiler_stdlib"] + deps,
    )

android_benchmark_apk = macro(
    implementation = _benchmark_impl,
    attrs = {
        "srcs": attr.label_list(allow_files = [".kt"], mandatory = True, configurable = False),
        "custom_package": attr.string(mandatory = True, configurable = False),
        "manifest": attr.label(allow_single_file = [".xml"], mandatory = True),
        "min_sdk": attr.int(default = 29, configurable = False),
        "target_sdk": attr.int(default = 37, configurable = False),
        "deps": attr.label_list(configurable = False),
    },
)
