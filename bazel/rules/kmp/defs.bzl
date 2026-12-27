"""Public Kotlin module and framework macros."""

load(":conventions.bzl", _LANGUAGE_VERSION = "LANGUAGE_VERSION")
load(":kmp_framework.bzl", _kmp_framework = "kmp_framework")
load(":kmp_module.bzl", _kmp_module = "kmp_module")

visibility("public")

LANGUAGE_VERSION = _LANGUAGE_VERSION
kmp_framework = _kmp_framework
kmp_module = _kmp_module
