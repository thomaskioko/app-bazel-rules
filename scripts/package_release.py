#!/usr/bin/env python3
"""Build an archive, a checksum and GitHub notes from the reviewed commit."""

import argparse
import hashlib
import re
import subprocess
from pathlib import Path

REPOSITORY = "https://github.com/thomaskioko/app-bazel-rules"
PATCH = re.compile(r"v0\.0\.([1-9][0-9]*)")


def release_entry(changelog, tag=None):
    sections = re.split(r"^## (.+)$", changelog, flags=re.MULTILINE)
    if len(sections) < 3 or not PATCH.fullmatch(sections[1]):
        raise ValueError("The first changelog entry must be a v0.0.x patch")
    current, description = sections[1], sections[2].strip()
    if tag is not None and current != tag:
        raise ValueError(f"Tag {tag} does not match the first changelog entry {current}")
    if not description:
        raise ValueError(f"Add release notes for {current}")
    return current, description


def pin(tag, digest, url=None):
    prefix = "app_bazel_rules-" + tag[1:]
    url = url or f"{REPOSITORY}/releases/download/{tag}/{prefix}.tar.gz"
    return f'''bazel_dep(name = "app_bazel_rules")
archive_override(
    module_name = "app_bazel_rules",
    urls = ["{url}"],
    strip_prefix = "{prefix}",
    sha256 = "{digest}",
)'''


def package(destination, tag=None):
    changelog = subprocess.check_output(["git", "show", "HEAD:CHANGELOG.md"], text=True)
    version, description = release_entry(changelog, tag)
    destination.mkdir(parents=True, exist_ok=True)
    prefix = "app_bazel_rules-" + version[1:]
    archive = destination / (prefix + ".tar.gz")
    subprocess.run([
        "git", "archive", "--format=tar.gz", f"--prefix={prefix}/",
        f"--output={archive}", "HEAD",
    ], check=True)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (destination / "SHA256SUMS").write_text(f"{digest}  {archive.name}\n")
    notes = f"""{description}

## Install

Use the following pin in your root `MODULE.bazel`. Keep the Kotlin compiler and
`rules_kmp` settings in the root as described in the [setup guide]({REPOSITORY}/tree/{version}#development).

```starlark
{pin(version, digest)}
```

[Changelog]({REPOSITORY}/blob/{version}/CHANGELOG.md)
"""
    (destination / "notes.md").write_text(notes)
    return archive, version, digest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", help="require the changelog to match the release tag")
    args = parser.parse_args()
    package(Path("dist"), args.tag)
