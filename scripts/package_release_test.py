import unittest

from package_release import pin, release_entry


class ReleaseTest(unittest.TestCase):
    def test_only_the_current_patch_appears_in_notes(self):
        notes = "# Changelog\n\n## v0.0.2\n\n### Fixed\n\n- New\n\n## v0.0.1\n\n- Old"
        self.assertEqual(release_entry(notes, "v0.0.2"), ("v0.0.2", "### Fixed\n\n- New"))

    def test_rejects_non_patch_tags_empty_notes_and_outdated_tags(self):
        for heading in ("v0.1.0", "v0.0.0", "v0.0.02", "v0.0.1-rc", "unreleased"):
            with self.assertRaises(ValueError):
                release_entry(f"## {heading}\n- Example", heading)
        with self.assertRaises(ValueError):
            release_entry("## v0.0.1\n\n")
        with self.assertRaises(ValueError):
            release_entry("## v0.0.2\n- Example", "v0.0.1")

    def test_pin_matches_the_download_name_and_checksum(self):
        result = pin("v0.0.1", "a" * 64)
        self.assertIn("/download/v0.0.1/app_bazel_rules-0.0.1.tar.gz", result)
        self.assertIn('strip_prefix = "app_bazel_rules-0.0.1"', result)
        self.assertIn('sha256 = "' + "a" * 64 + '"', result)


if __name__ == "__main__":
    unittest.main()
