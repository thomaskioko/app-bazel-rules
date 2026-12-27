"""Compare generated Android inputs after independent Gradle and Bazel builds."""
import argparse
import json
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from generate_android_app import APP, closure, read_app, target


KSP_TASKS = {
    "kspCommonMainMetadata": ("kspCommonMainKotlinMetadata", "metadata/commonMain", "commonMain"),
    "kspJvm": ("kspKotlinJvm", "jvm/jvmMain", "androidMain"),
    "ksp": ("kspReleaseKotlin", "release", "androidMain"),
    "kspAndroid": ("kspAndroidMain", "android/androidMain", "androidMain"),
}
OBJC_ONLY = {
    "@file:OptIn(ExperimentalObjCRefinement::class)",
    "import kotlin.OptIn",
    "import kotlin.experimental.ExperimentalObjCRefinement",
    "import kotlin.native.HiddenFromObjC",
    "@HiddenFromObjC",
}


def android_lines(text):
    # The navigation processor adds Objective-C visibility only in metadata mode.
    return [line for line in text.splitlines() if line.strip() and line.strip() not in OBJC_ONLY]


def compare_sources(folder, archive, navigation=False, extra=None):
    def lines(text):
        return android_lines(text) if navigation else text.splitlines()

    expected = {file.relative_to(folder).as_posix(): lines(file.read_text()) for file in folder.rglob("*.kt")}
    if extra:
        expected.update({file.relative_to(extra).as_posix(): lines(file.read_text()) for file in extra.rglob("*.kt")})
    with ZipFile(archive) as srcjar:
        actual = {name: lines(srcjar.read(name).decode()) for name in srcjar.namelist() if name.endswith(".kt")}
    changed = sorted(name for name in expected.keys() | actual.keys() if expected.get(name) != actual.get(name))
    if changed:
        raise ValueError(f"{archive} differs from Gradle in {changed}")
    return len(actual)


def check_moko(root, path, module):
    generated = root / module["dir"] / "build/generated"
    resources = generated / "moko-resources"
    bazel = root / "bazel-bin" / APP
    name = target(path) + "_moko"
    keys = generated / "resources" if module["moko"]["resource_keys"] else None
    common = compare_sources(resources / "commonMain/src", bazel / f"{name}_common.srcjar", extra=keys)
    android = compare_sources(resources / "androidMain/src", bazel / f"{name}_android.srcjar")
    if not common or not android:
        raise ValueError(f"{path} missing generated Kotlin")

    def values(folder):
        # Gradle also emits empty day and night color containers for string-only modules.
        return {file.relative_to(folder): file.read_bytes() for file in folder.rglob("*.xml")
                if len(ET.parse(file).getroot())}

    expected = values(resources / "androidMain/res")
    actual = values(bazel / name / "res")
    if not expected or expected != actual:
        changed = sorted(str(key) for key in actual.keys() | expected.keys() if actual.get(key) != expected.get(key))
        raise ValueError(f"{path} generated Android resources differ from Gradle in {changed}")
    print(f"{path} matched {common + android} Kotlin files and {len(expected)} Android resource files")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--generate", action="store_true", help="run the Gradle generators first")
    args = parser.parse_args(argv)
    root = args.root
    projects = json.loads((root / "build/bazel/model/android/app.json").read_text())["projects"]
    checks = {}
    resources = {}
    for path in closure(root, projects, read_app(root)):
        module = projects[path]
        if module.get("moko"):
            resources[path] = module
        for configuration, processors in module.get("ksp", {}).items():
            task, directory, group = KSP_TASKS[configuration]
            checks[path + ":" + task] = (
                root / module["dir"] / "build/generated/ksp" / directory / "kotlin",
                root / "bazel-bin" / APP / f"{target(path)}_ksp_{group}.srcjar",
                configuration == "kspCommonMainMetadata" and any(
                    ":codegen-processor:" in processor for processor in processors
                ),
            )
    if not checks:
        raise ValueError("No Android KSP actions in the model")
    if args.generate:
        tasks = list(checks)
        for path, module in resources.items():
            tasks += [path + ":generateMRcommonMain", path + ":generateMRandroidMain"]
            if module["moko"]["resource_keys"]:
                tasks.append(path + ":generateMokoStrings")
        subprocess.run(["./gradlew", *tasks, "-Papp.debugOnly=false", "--console=plain"], cwd=root, check=True)
    for path, module in resources.items():
        check_moko(root, path, module)
    for task, check in checks.items():
        count = compare_sources(*check)
        if not count and task.endswith((":kspCommonMainKotlinMetadata", ":kspReleaseKotlin")):
            raise ValueError(f"{task} generated no Kotlin sources")
        print(f"{task} matched {count} Kotlin sources")


if __name__ == "__main__":
    main()
