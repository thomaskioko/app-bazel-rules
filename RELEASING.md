# Patch releases

The maintainer chooses when to tag a patch. The tag triggers the tests and publication.
The workflow accepts `v0.0.x` only. The maintainer will decide when to open the next minor series.

1. Add the next patch at the top of [CHANGELOG.md](CHANGELOG.md) in a pull request.
   Start with any breaking changes and migration steps, then describe fixes and additions for app developers.
   Link the relevant pull requests. Keep dependency details only when users need to act.
2. After all checks pass and the pull request merges, update your clean main checkout
   and verify the commit. Replace the example with the reviewed version.

   ```sh
   git switch main
   git pull --ff-only origin main
   git log -1 --oneline
   git tag -a v0.0.1 -m "Release v0.0.1"
   git push origin refs/tags/v0.0.1
   ```

3. Check the tag run in Actions. The consumer job verifies the tag points at main
   and matches the newest entry. It builds a Kotlin framework and a Swift test bundle
   in a separate root using the archive and its SHA-256. The Android job
   also builds the instrumentation APK from the archive. After all four checks pass,
   the publish job checks the digest, attaches the tested archive and `SHA256SUMS`
   to a draft, and publishes the release with the installation snippet.
4. Download both assets into an empty folder and run `shasum -a 256 -c SHA256SUMS`.
   Copy the module pin from the release notes into the app. Use a new patch for fixes.
   To roll back, restore the previous pin in the app.

Retry a failed upload from the failed job. The workflow can finish an existing draft.
It refuses to replace a published release or publish a patch older than a released version. Never move a tag after publishing.

For a local rehearsal on macOS, run `python3 -B scripts/package_release_test.py`
and `python3 -B scripts/test_consumer.py` from a clean checkout. With the Android SDK installed,
also run `python3 -B scripts/test_consumer.py --android`.
Inspect `dist/notes.md` and the archive before tagging.

## References

[Pocket Casts](https://github.com/Automattic/pocket-casts-android/blob/main/CHANGELOG.md)
keeps changes grouped by version. [Bitwarden](https://github.com/bitwarden/android/releases)
pairs release highlights with links to pull requests. The
[Bazel rules template](https://github.com/bazel-contrib/rules-template)
documents packaging a versioned archive for downstream builds.
