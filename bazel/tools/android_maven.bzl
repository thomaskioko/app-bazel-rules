"""Import one Gradle variant's resolved artifacts, including its Android-specific AARs."""

visibility("public")

_GOOGLE = "https://dl.google.com/dl/android/maven2/"
_CENTRAL = "https://repo.maven.apache.org/maven2/"

# KSP's common platform reads a KLIB rooted at default/. A published KMP
# metadata JAR nests those same files under commonMain/.
_METADATA_BUILD = """
load("@rules_kmp//maven:import.bzl", "maven_klib")

_FILES = glob(["default/**"], allow_empty = False)

genrule(
    name = "common_metadata",
    srcs = _FILES,
    outs = ["common.klib"],
    tools = ["@bazel_tools//tools/zip:zipper"],
    cmd = "$(execpath @bazel_tools//tools/zip:zipper) c $@ " + " ".join([path + "=$(location " + path + ")" for path in _FILES]),
)

maven_klib(
    name = "annotations",
    klibs = [":common_metadata"],
    target = "common",
    visibility = ["//visibility:public"],
)
"""

def _urls(group, path):
    if group.startswith(("androidx.", "com.android.", "com.google.android.", "com.google.firebase")):
        return [_GOOGLE + path, _CENTRAL + path]
    if group == "com.github.requery":
        return ["https://jitpack.io/" + path]
    return [_CENTRAL + path, _GOOGLE + path]

def _android_maven_impl(ctx):
    lines = [
        'load("@rules_kmp//maven:import.bzl", "maven_aar", "maven_jar")',
        'package(default_visibility = ["//visibility:public"])',
    ]
    downloads = []
    stdlib = None
    for artifact in json.decode(ctx.read(ctx.attr.lock)):
        group = artifact["group"]
        module = artifact["module"]
        version = artifact["version"]
        extension = artifact["extension"]
        classifier = artifact.get("classifier", "")
        suffix = "-" + classifier if classifier else ""
        name = (group + "_" + module + suffix).replace(".", "_").replace("-", "_").replace("+", "_")
        filename = "%s-%s%s.%s" % (module, version, suffix, extension)
        path = "/".join([group.replace(".", "/"), module, version, filename])
        deps = [":" + dep for dep in artifact.get("deps", [])]
        coordinates = group + ":" + module + ":" + version
        if artifact.get("metadata"):
            ctx.download_and_extract(
                url = _urls(group, path),
                sha256 = artifact["sha256"],
                type = "zip",
                stripPrefix = "commonMain",
                output = name,
            )
            ctx.file(name + "/BUILD.bazel", _METADATA_BUILD)
            continue
        if name == "org_jetbrains_kotlin_kotlin_stdlib":
            # The Kotlin toolchain supplies this same runtime to every compilation.
            lines.append('alias(name = %r, actual = "@rules_kmp//kotlin/toolchains:compiler_stdlib")' % name)
            stdlib = path
        elif extension == "aar":
            lines.append("maven_aar(name = %r, coordinates = %r, aar = %r, deps = %r)" % (name, coordinates, path, deps))
        elif extension == "jar":
            lines.append("maven_jar(name = %r, coordinates = %r, jars = [%r], deps = %r)" % (name, coordinates, path, deps))
        else:
            fail("Unsupported Android artifact: %s" % path)
        downloads.append(ctx.download(
            url = _urls(group, path),
            output = path,
            sha256 = artifact["sha256"],
            block = False,
        ))
    for download in downloads:
        download.wait()
    if stdlib and ctx.read(stdlib) != ctx.read(Label("@kotlin_compiler//:lib/kotlin-stdlib.jar")):
        fail("The Gradle variant and rules_kmp must use the same Kotlin standard library")
    ctx.file("BUILD.bazel", "\n".join(lines) + "\n")

android_maven = repository_rule(
    implementation = _android_maven_impl,
    attrs = {"lock": attr.label(allow_single_file = [".json"], mandatory = True)},
)
