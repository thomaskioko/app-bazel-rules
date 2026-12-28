#!/usr/bin/env python3
"""Use only the packaged macros from a second Bazel root."""

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

from package_release import android_overrides, package, pin


def prepare(root, archive, version, digest):
    # The consumer owns its toolchain, Maven pins and compiler plugin targets.
    for name in (".bazelrc", ".bazelversion", "bazel/downloader.cfg", "bazel/BUILD.bazel", "bazel/maven_lock.json"):
        (root / name).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(name, root / name)
    shutil.copytree("bazel/rules/plugins", root / "bazel/rules/plugins")
    module = Path("MODULE.bazel").read_text()
    module = module.replace('module(name = "app_bazel_rules")', 'module(name = "consumer")\n' + pin(version, digest, archive.resolve().as_uri()))
    module = module.replace('use_repo_rule("//bazel/rules/', 'use_repo_rule("@app_bazel_rules//bazel/rules/')
    (root / "MODULE.bazel").write_text(module)
    android = Path("bazel/android/tests")
    shutil.copytree(android, root / android)
    (root / android.parent / "BUILD.bazel").touch()
    (root / android.parent / "overrides.MODULE.bazel").write_text(android_overrides(archive, version, local=root))
    for path in (root / android / "BUILD.bazel", root / android / "tests.bzl"):
        path.write_text(path.read_text().replace('load("//bazel/rules/', 'load("@app_bazel_rules//bazel/rules/'))
    fixtures = Path("bazel/rules/tests/fixtures")
    for name in ("plain/base", "framework", "swift"):
        shutil.copytree(fixtures / name, root / fixtures / name)
        build = root / fixtures / name / "BUILD.bazel"
        build.write_text(build.read_text().replace('load("//bazel/rules/', 'load("@app_bazel_rules//bazel/rules/'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag")
    parser.add_argument("--android", action="store_true", help="build the instrumentation APK instead of Apple targets")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        prepare(root, *package(Path("dist"), args.tag))
        # Fail if any extractor falls back to launching a process per archive.
        targets = [
            "--config=android",
            "--strategy=ParseAndroidResources=worker",
            "--strategy=AarResourcesExtractor=worker",
            "--strategy=AarEmbeddedJarsExtractor=worker",
            "--strategy=AarNativeLibsFilter=worker",
            "--strategy=AarEmbeddedProguardExtractor=worker",
            "//bazel/android/tests:all",
        ] if args.android else [
            "//bazel/rules/tests/fixtures/framework:header_test",
            "//bazel/rules/tests/fixtures/swift:build_test",
        ]
        try:
            subprocess.run(["bazel", "test", "--config=ci", "--lockfile_mode=update", *targets], cwd=root, check=True)
        finally:
            subprocess.run(["bazel", "clean", "--expunge"], cwd=root, check=True)


if __name__ == "__main__":
    main()
