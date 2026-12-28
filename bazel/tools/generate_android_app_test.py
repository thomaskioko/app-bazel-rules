import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).parent))
import generate_android_app as generator
from check_android_codegen import compare_sources, main as check_codegen


class AndroidAppTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.model = {"projects": {}, "libraries": {}, "artifacts": {}}
        self.settings = dict(test_tags_project=":qa:ids", app_config_project=":platform:build-settings:runtime",
                             module_prefix="reader", namespace_prefix="org.example.reader")
        self.config = self.root / "bazel/app.json"
        self.config.parent.mkdir()
        self.config.write_text(json.dumps({"android": self.settings}))

    def write_model(self):
        model = self.root / "build/bazel/model/android/app.json"
        model.parent.mkdir(parents=True)
        model.write_text(json.dumps(self.model))

    def module(self, path, **values):
        directory = path[1:].replace(":", "/")
        folder = self.root / directory
        common = folder / "src/commonMain/kotlin"
        common.mkdir(parents=True)
        (common / "Source.kt").touch()
        (folder / "BUILD.bazel").write_text("kmp_module()")
        module = dict(
            dir=directory, namespace=None, source_sets=["commonMain", "androidMain"],
            modules=[], deps=[], databases=[], plugins=[], generated=[], opt_ins=[], metro_options=[], compose_options=[],
        )
        module.update(values)
        self.model["projects"][path] = module
        return folder

    def test_excludes_unsupported_projects_and_their_consumers(self):
        self.module(":api")
        self.module(":hidden", generated=["build_config"])
        self.module(":processor", plugins=["com.google.devtools.ksp.symbol-processing"])
        self.module(":ui", deps=[":hidden", ":api"])
        self.module(":unsupported", source_sets=["androidMain"])
        platform = self.module(":platform") / "src/androidMain"
        platform.mkdir()
        (platform / "res").mkdir()
        (platform / "res/strings.xml").touch()
        libraries = generator.closure(self.root, self.model["projects"], generator.read_app(self.root))
        self.assertEqual(libraries, {":api": {"commonMain": ["//api:api_commonMain"]}})

    def test_reuses_platform_inputs_compiler_plugins_and_generated_database(self):
        self.module(":qa:ids")
        android = self.module(
            ":data:database", namespace="app.data", deps=[":qa:ids"],
            databases=["LocalDb"], plugins=list(generator.PLUGINS),
            metro_options=["enabled=true", "compiler-version="],
        ) / "src/androidMain"
        (android / "kotlin").mkdir(parents=True)
        (android / "kotlin/Platform.kt").touch()
        (android / "AndroidManifest.xml").touch()
        files = generator.outputs(self.root, self.model)
        package = files[Path("data/database/src/androidMain/BUILD.bazel")]
        self.assertIn('glob(["kotlin/**/*.kt"])', package)
        self.assertIn('["AndroidManifest.xml"]', package)
        build = files[generator.APP / "BUILD.bazel"]
        self.assertIn("//data/database:database_LocalDb", build)
        self.assertIn("//data/database/src/androidMain:androidMain", build)
        self.assertIn("//data/database/src/androidMain:AndroidManifest.xml", build)
        self.assertIn("//qa/ids", build)
        self.assertEqual(build.count("kmp_library("), 1)
        self.assertIn('":serialization"', build)
        self.assertIn('":metro"', build)
        self.assertIn('"enabled=true"', build)
        self.assertNotIn("compiler-version", build)
        self.assertIn('srcjars = {\n        "commonMain": ["//data/database:database_LocalDb"]', build)

    def test_android_release_reads_both_kotlin_roots_and_declares_compose_inputs(self):
        folder = self.module(":example", namespace="test.ui", source_sets=["main"],
                             android_sources=["src/main/java", "src/main/kotlin"], android_options=["-jvm-default=enable"],
                             plugins=[generator.COMPOSE], compose_options=["stabilityConfigurationPath=compose-stability.conf"])
        for lang in ("java", "kotlin"):
            main = folder / "src/main" / lang
            main.mkdir(parents=True)
            (main / "Sample.kt").touch()
        files = generator.outputs(self.root, self.model)
        self.assertIn('glob(["java/**/*.kt", "kotlin/**/*.kt"])', files[Path("example/src/main/BUILD.bazel")])
        self.assertIn('inputs = ["//:compose-stability.conf"]', files[generator.APP / "BUILD.bazel"])
        build = files[generator.APP / "BUILD.bazel"]
        self.assertIn('load("@app_bazel_rules//bazel/rules/kmp:defs.bzl", "LANGUAGE_VERSION")', build)
        self.assertIn('load("@app_bazel_rules//bazel/rules/android:defs.bzl", "ANDROID_JAR")', build)
        self.assertNotIn("compiler-inputs.patch", build)
        self.assertIn('":compose"', files[generator.APP / "BUILD.bazel"])
        self.assertEqual(files, generator.outputs(self.root, self.model))
        (main / "Other.java").touch()
        with self.assertRaisesRegex(ValueError, "Unsupported Android sources"):
            generator.outputs(self.root, self.model)

    def test_app_config_uses_the_private_repository_instead_of_exporting_values(self):
        self.module(":platform:build-settings:runtime", generated=["build_config"])
        files = generator.outputs(self.root, self.model)
        build = files[generator.APP / "BUILD.bazel"]
        self.assertIn("@build_config_platform_build_settings_runtime//:BuildConfig.kt", build)
        self.assertIn('tags = ["no-cache", "no-remote"]', build)
        self.assertIn('module_name = "reader.platform.build-settings.runtime"', build)
        self.assertIn('namespace = "org.example.reader.platform.buildsettings.runtime"', build)
        self.assertNotIn("ACCESS_TOKEN", build)

    def test_profile_exports_resources_from_configured_modules(self):
        resources = {":app": ["res/drawable/book.xml"], ":ui:theme": ["res/values/title.xml"]}
        self.settings.update(profile_resources=resources, version_name_suffix="-local")
        self.config.write_text(json.dumps({"android": self.settings}))
        self.model["application"] = dict(id="org.example.reader", min_sdk=28, target_sdk=36)
        (self.root / "version.txt").write_text("BUILD_NUMBER = 7\nVERSION_NUMBER = 1.2\n")
        for path, files in resources.items():
            folder = self.module(path, namespace="org.example.reader." + path.split(":")[-1],
                                 source_sets=["main"], android_options=[],
                                 android_sources=["src/main/java", "src/main/kotlin"],
                                 deps=[":ui:theme"] if path == ":app" else []) / "src/main"
            (folder / "kotlin").mkdir(parents=True)
            (folder / "kotlin/Source.kt").touch()
            (folder / "AndroidManifest.xml").write_text('<manifest android:name=".Activity"/>')
            (folder / files[0]).parent.mkdir(parents=True)
            (folder / files[0]).touch()
        generated = generator.outputs(self.root, self.model)
        build = generated[generator.APP / "BUILD.bazel"]
        self.assertIn('"//app/src/main:res/drawable/book.xml"', build)
        self.assertIn('"//ui/theme/src/main:res/values/title.xml"', build)
        self.assertIn('"versionName": "1.2-local"', build)
        self.assertIn('exports_files(["res/values/title.xml"]', generated[Path("ui/theme/src/main/BUILD.bazel")])
        self.assertIn('android:name="org.example.reader.app.Activity"', generated[generator.APP / "ProfileManifest.xml"])
        (self.root / "ui/theme/src/main/res/values/title.xml").unlink()
        with self.assertRaisesRegex(ValueError, "Missing profile resources"):
            generator.outputs(self.root, self.model)

    def test_android_processor_uses_the_consumer_test_tags_target(self):
        self.module(":qa:ids")
        self.module(":shelf", deps=[":qa:ids"], plugins=[generator.KSP],
                    ksp={"kspJvm": ["org.example:processor:1.0"]})
        tools = {"org.example:processor": {"version": "1.0"}}
        (self.root / "bazel/maven_lock.json").write_text(json.dumps({"platforms": {"tools": tools}}))
        build = generator.outputs(self.root, self.model)[generator.APP / "BUILD.bazel"]
        self.assertIn('"//qa/ids:ids_android"', build)
        self.assertIn('"//qa/ids"', build)
        self.assertEqual(build.count('module_name = "reader.shelf"'), 2)

    def test_rejects_invalid_android_settings_without_writing(self):
        self.module(":api")
        self.write_model()
        for key, value in [("test_tags_project", "qa/ids"), ("namespace_prefix", "invalid-name"),
                           ("profile_resources", {":app": ["res/../secret.xml"]})]:
            with self.subTest(key=key), redirect_stderr(io.StringIO()) as error:
                self.config.write_text(json.dumps({"android": {**self.settings, key: value}}))
                self.assertEqual(generator.main(["--root", str(self.root), "--check"]), 1)
                self.assertIn("android." + key, error.getvalue())
                self.assertFalse((self.root / generator.APP).exists())

    def test_codegen_checker_uses_the_consumer_model_and_archives(self):
        module = self.module(":logic", plugins=[generator.KSP], ksp={"kspJvm": ["org.example:processor:1.0"]})
        self.write_model()
        generated = module / "build/generated/ksp/jvm/jvmMain/kotlin"
        generated.mkdir(parents=True)
        (generated / "Graph.kt").write_text("class Graph")
        archive = self.root / "bazel-bin" / generator.APP / "logic_ksp_androidMain.srcjar"
        archive.parent.mkdir(parents=True)
        with ZipFile(archive, "w") as jar:
            jar.writestr("Graph.kt", "class Graph")
        with redirect_stdout(io.StringIO()) as report:
            check_codegen(["--root", str(self.root)])
        self.assertIn(":logic:kspKotlinJvm matched 1 Kotlin sources", report.getvalue())

    def test_full_app_fails_closed_for_an_unknown_direct_dependency(self):
        self.module(":api")
        self.module(":app", deps=[":api", ":unsupported"])
        self.model["application"] = {}
        with self.assertRaisesRegex(ValueError, "requires all direct"):
            generator.outputs(self.root, self.model)

    def test_keeps_the_android_fragment_for_shared_sources(self):
        self.module(":features:home:nav")
        self.module(":core:connectivity:implementation")
        android = self.root / "core/connectivity/implementation/src/androidMain"
        (android / "kotlin").mkdir(parents=True)
        (android / "kotlin/Platform.kt").touch()
        build = generator.outputs(self.root, self.model)[generator.APP / "BUILD.bazel"]
        self.assertIn('"commonMain": ["//features/home/nav:nav_commonMain"]', build)
        self.assertIn('"androidMain": ["//core/connectivity/implementation/src/androidMain:androidMain"]', build)
        self.assertIn('platform_srcs = {"androidMain": []}', build)

    def test_exports_a_manifest_without_an_empty_glob(self):
        folder = self.module(":core") / "src/androidMain"
        folder.mkdir()
        (folder / "AndroidManifest.xml").touch()
        files = generator.outputs(self.root, self.model)
        package = files[Path("core/src/androidMain/BUILD.bazel")]
        self.assertIn("exports_files(", package)
        self.assertNotIn("glob(", package)
        self.assertNotIn("//core/src/androidMain:androidMain", files[generator.APP / "BUILD.bazel"])

    def test_declares_generated_kotlin_and_resources_for_each_locale(self):
        settings = dict(package_name="sample.text", class_name="MR", visibility="Public",
                        strict_line_breaks=False, resource_keys=True)
        folder = self.module(":text", namespace="sample.android", generated=["moko"], moko=settings)
        resources = folder / "src/commonMain/moko-resources"
        for locale in ("base", "fr"):
            (resources / locale).mkdir(parents=True)
            for kind in ("strings", "plurals"):
                (resources / locale / f"{kind}.xml").touch()
        build = generator.outputs(self.root, self.model)[generator.APP / "BUILD.bazel"]
        self.assertIn("--android-namespace sample.android", build)
        self.assertIn('"commonMain": [":text_moko_common.srcjar"]', build)
        self.assertIn('tools = ["@app_bazel_rules//bazel/rules/codegen/moko:generator"]', build)
        self.assertIn('"androidMain": [":text_moko_android.srcjar"]', build)
        self.assertIn('":text_moko/res/values/multiplatform_strings.xml"', build)
        self.assertIn('":text_moko/res/values-fr/multiplatform_plurals.xml"', build)
        (resources / "base/colors.xml").touch()
        with self.assertRaisesRegex(ValueError, "Unsupported Android moko"):
            generator.outputs(self.root, self.model)

    def test_preserves_hand_written_packages(self):
        folder = self.module(":core") / "src/androidMain"
        folder.mkdir()
        (folder / "BUILD.bazel").write_text("custom_rule()")
        with self.assertRaisesRegex(ValueError, "manual"):
            generator.outputs(self.root, self.model)

    def test_report_only_lists_the_first_blockers_and_writes_nothing(self):
        self.module(":api")
        self.module(":blocked", generated=["custom"])
        self.module(":consumer", deps=[":blocked"])
        self.module(":app", deps=[":api", ":consumer"])
        self.write_model()
        with redirect_stdout(io.StringIO()) as report:
            self.assertEqual(generator.main(["--root", str(self.root), "--report"]), 0)
        self.assertIn("1/2 direct", report.getvalue())
        self.assertIn(":blocked custom", report.getvalue())
        self.assertNotIn(":consumer", report.getvalue())
        self.assertFalse((self.root / generator.APP).exists())

    def test_resolves_kmp_metadata_and_keeps_only_reachable_artifact_edges(self):
        self.module(":api", modules=["common"])
        self.model["libraries"] = {"common": ["android"], "android": ["core"], "core": [], "unused": []}
        self.model["artifacts"] = {
            name: dict(group="org.example", module=name, version="1", extension=extension, sha256="a" * 64)
            for name, extension in [("android", "aar"), ("core", "jar"), ("unused", "jar")]
        }
        labels, lock = generator.resolve(self.model, self.model["projects"])
        self.assertEqual(labels, {":api": ["org_example_android"]})
        self.assertEqual([artifact["module"] for artifact in lock], ["android", "core"])
        self.assertEqual(lock[0]["deps"], ["org_example_core"])
        self.model["artifacts"]["android"]["sha256"] = ""
        with self.assertRaisesRegex(ValueError, "pinned"):
            generator.resolve(self.model, self.model["projects"])
        self.model["libraries"]["core"] = ["common"]
        with self.assertRaisesRegex(ValueError, "cyclic"):
            generator.resolve(self.model, self.model["projects"])

    def test_routes_shared_output_to_the_platform_pass_and_checks_the_tool_version(self):
        processor = "org.example:processor:1.0"
        module = dict(ksp={"kspCommonMainMetadata": [processor], "kspJvm": [processor]},
                      ksp_metadata=[dict(group="org.example", module="annotations")])
        args = (":feature", module, {"commonMain": ["//feature:srcs"]}, [], ["//platform:deps"])
        with self.assertRaisesRegex(ValueError, "tools lock"):
            generator.processing(*args, {"org.example:processor": {"version": "0.9"}}, "reader.feature")
        lines, groups = generator.processing(*args, {"org.example:processor": {"version": "1.0"}}, "reader.feature")
        output = "\n".join(lines)
        self.assertEqual(output.count('module_name = "reader.feature"'), 2)
        self.assertIn('mode = "common"', output)
        self.assertIn('mode = "jvm"', output)
        self.assertIn('@android_app_maven//org_example_annotations:annotations', output)
        self.assertIn('srcjars = [":feature_ksp_commonMain"]', output)
        self.assertEqual(groups, {"commonMain": [":feature_ksp_commonMain"], "androidMain": [":feature_ksp_androidMain"]})

    def test_compares_shared_classes_and_checks_missing_and_changed_files(self):
        folder = self.root / "generated"
        folder.mkdir()
        source = folder / "Graph.kt"
        source.write_text("@HiddenFromObjC\nclass Graph")
        archive = self.root / "graph.srcjar"
        with ZipFile(archive, "w") as jar:
            jar.writestr("Graph.kt", "class Graph")
        self.assertEqual(compare_sources(folder, archive, navigation=True), 1)
        with self.assertRaisesRegex(ValueError, "Graph.kt"):
            compare_sources(folder, archive)
        source.write_text("class Other")
        with self.assertRaisesRegex(ValueError, "Graph.kt"):
            compare_sources(folder, archive, navigation=True)
        source.unlink()
        with self.assertRaisesRegex(ValueError, "Graph.kt"):
            compare_sources(folder, archive, navigation=True)

    def test_check_reports_drift_without_writing(self):
        self.module(":api")
        self.write_model()
        args = ["--root", str(self.root)]
        self.assertEqual(generator.main(args), 0)
        with patch.object(Path, "cwd", return_value=self.root):
            self.assertEqual(generator.main(["--check"]), 0)
        lock = self.root / generator.APP / "maven_lock.json"
        lock.write_text("stale")
        with redirect_stderr(io.StringIO()) as error:
            self.assertEqual(generator.main(args + ["--check"]), 1)
        self.assertIn("without --check", error.getvalue())
        self.assertIn("maven_lock.json", error.getvalue())
        self.assertEqual(lock.read_text(), "stale")


if __name__ == "__main__":
    unittest.main()
