import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

TOOLS = Path(__file__).parent
ANDROID = "{http://schemas.android.com/apk/res/android}"


class GenerateAndroidBenchmarkTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.model = json.loads((TOOLS / "testdata/android/benchmark.json").read_text())
        self.model_file = self.root / "build/bazel/model/benchmark/android.json"
        self.model_file.parent.mkdir(parents=True)
        self.source = self.root / "benchmark/src/main/AndroidManifest.xml"
        self.source.parent.mkdir(parents=True)
        self.source.write_text("<manifest />")
        self.lock = self.root / "bazel/android_maven_lock.json"
        self.lock.parent.mkdir()
        self.config = self.root / "bazel/app.json"
        self.config.write_text(json.dumps({"android": {"test_tags_project": ":core:test-tags"}}))
        self.manifest = self.root / "benchmark/AndroidManifest.xml"
        self.build = self.root / "benchmark/BUILD.bazel"

    def generate(self, *arguments):
        self.model_file.write_text(json.dumps(self.model))
        return subprocess.run(
            [sys.executable, str(TOOLS / "generate_android_benchmark.py"), "--root", self.root, *arguments],
            capture_output=True,
            text=True,
        )

    def test_should_load_the_apps_own_test_tags_library(self):
        self.config.write_text(json.dumps({"android": {"test_tags_project": ":shared:ids"}}))
        self.model["projects"] = [":shared:ids"]
        result = self.generate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"//shared/ids:ids_android"', self.build.read_text())
        self.assertEqual(self.generate("--check").returncode, 0)

    def test_should_generate_self_instrumentation_and_the_locked_classpath_given_a_test_variant(self):
        result = self.generate()

        self.assertEqual(result.returncode, 0, result.stderr)
        build = self.build.read_text()
        self.assertIn("android_benchmark_apk(", build)
        self.assertIn('load("@app_bazel_rules//bazel/rules/android:defs.bzl", "android_benchmark_apk")', build)
        self.assertIn('custom_package = "com.example.benchmark"', build)
        self.assertIn("min_sdk = 30", build)
        self.assertIn("target_sdk = 36", build)
        self.assertIn('"//core/test-tags:test-tags_android"', build)
        self.assertIn('"@android_maven//:androidx_benchmark_benchmark_macro_junit4"', build)
        self.assertNotIn("androidx_annotation_annotation_jvm", build)
        self.assertEqual(json.loads(self.lock.read_text()), self.model["artifacts"])
        manifest = ET.parse(self.manifest).getroot()
        instrumentation = manifest.find("instrumentation")
        self.assertEqual(manifest.get("package"), "com.example.benchmark")
        self.assertEqual(instrumentation.get(ANDROID + "name"), self.model["runner"])
        self.assertEqual(instrumentation.get(ANDROID + "targetPackage"), manifest.get("package"))

    def test_should_keep_all_generated_files_stable_given_the_same_model(self):
        self.assertEqual(self.generate().returncode, 0)
        previous = {path: path.stat().st_mtime_ns for path in [self.build, self.manifest, self.lock]}

        self.assertEqual(self.generate().returncode, 0)

        self.assertEqual(previous, {path: path.stat().st_mtime_ns for path in previous})

    def test_should_report_drift_without_writing_given_check(self):
        self.assertEqual(self.generate().returncode, 0)
        self.assertEqual(self.generate("--check").returncode, 0)
        self.build.write_text("changed")
        self.manifest.unlink()
        previous_lock = self.lock.read_text()
        self.model["artifacts"][0]["version"] = "1.8.2"

        result = self.generate("--check")

        self.assertEqual(result.returncode, 1)
        self.assertIn("without --check", result.stderr)
        for path in [self.build, self.manifest, self.lock]:
            self.assertIn(str(path.relative_to(self.root)), result.stderr)
        self.assertEqual(self.build.read_text(), "changed")
        self.assertFalse(self.manifest.exists())
        self.assertEqual(self.lock.read_text(), previous_lock)

    def test_should_reject_an_unsupported_variant_given_different_runner_options_or_project_dependencies(self):
        for key, value in [("runner_arguments", {}), ("projects", []), ("desugaring", False), ("dependencies", [])]:
            with self.subTest(key=key):
                previous = self.model[key]
                self.model[key] = value
                self.assertEqual(self.generate().returncode, 1)
                self.model[key] = previous
        self.assertFalse(self.build.exists())

    def test_should_reject_unpinned_or_incomplete_artifacts_given_invalid_metadata(self):
        artifact = self.model["artifacts"][0]
        for key, value in [("sha256", ""), ("extension", "pom"), ("deps", ["missing"])]:
            with self.subTest(key=key):
                previous = artifact[key]
                artifact[key] = value
                self.assertEqual(self.generate().returncode, 1)
                artifact[key] = previous
        self.model["artifacts"].append(artifact)
        self.assertIn("Duplicate", self.generate().stderr)
        self.assertFalse(self.lock.exists())

    def test_should_report_manifest_drift_given_new_gradle_entries(self):
        self.source.write_text("<manifest><application /></manifest>")

        result = self.generate()

        self.assertEqual(result.returncode, 1)
        self.assertIn("Gradle manifest", result.stderr)
        self.assertFalse(self.manifest.exists())


if __name__ == "__main__":
    unittest.main()
