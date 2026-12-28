"""Check the instrumentation package and its Kotlin compilation."""

load("@bazel_skylib//lib:unittest.bzl", "asserts", "unittest")
load("@rules_java//java/common:java_info.bzl", "JavaInfo")
load("@rules_java//java/common:proguard_spec_info.bzl", "ProguardSpecInfo")
load("@rules_testing//lib:analysis_test.bzl", "analysis_test")
load("@rules_testing//lib:truth.bzl", "matching")
load("//bazel/rules/android:defs.bzl", "instrumentation_manifest_values")

# The benchmark skips shrinking. Request the ProGuard output to exercise its extractor too.
def _archive_specs_impl(ctx):
    return [DefaultInfo(files = ctx.attr.archive[ProguardSpecInfo].specs)]

archive_specs = rule(
    implementation = _archive_specs_impl,
    attrs = {"archive": attr.label(mandatory = True, providers = [ProguardSpecInfo])},
)

def _manifest_test_impl(ctx):
    env = unittest.begin(ctx)
    asserts.equals(env, {
        "applicationId": "fixture.custom",
        "minSdkVersion": "30",
        "targetSdkVersion": "36",
    }, instrumentation_manifest_values("fixture.custom", 30, 36))
    return unittest.end(env)

_manifest_test = unittest.make(_manifest_test_impl)

def _compile_test_impl(env, target):
    env.expect.that_target(target).has_provider(JavaInfo)
    action = env.expect.that_target(target).action_named("KotlinCompile")
    action.argv().contains("androidMain=bazel/android/tests/SmokeTest.kt")
    argv = action.actual.argv
    env.expect.that_str(argv[argv.index("-jvm-target") + 1]).equals("21")
    classpath = argv[argv.index("-classpath") + 1].split(":")
    filtered = env.expect.that_target(target).action_named("KotlinClasspathFilter")
    filtered.inputs().contains_predicate(matching.file_basename_equals("tags-abi.jar"))
    env.expect.that_collection([jar for jar in classpath if jar.endswith("/android.jar")]).has_size(1)

def _profile_test_impl(env, target):
    inputs = env.expect.that_target(target).action_named("KotlinCompile").inputs()
    inputs.contains_predicate(matching.file_basename_equals("stability.conf"))
    inputs.contains_predicate(matching.file_basename_equals("tags.jar"))

def _source_sets_test_impl(env, target):
    argv = env.expect.that_target(target).action_named("KotlinCompile").argv()
    argv.contains("commonMain=bazel/android/tests/TestTags.kt")
    argv.contains("androidMain=bazel/android/tests/Platform.android.kt")
    argv.contains("androidMain:commonMain")

def android_test_suite(name):
    analysis_test(
        name = name + "_profile",
        target = ":profile",
        impl = _profile_test_impl,
    )
    analysis_test(
        name = name + "_source_sets",
        target = ":tags",
        impl = _source_sets_test_impl,
    )
    _manifest_test(name = name + "_manifest")
    analysis_test(
        name = name + "_compile",
        target = ":consumer",
        impl = _compile_test_impl,
    )
