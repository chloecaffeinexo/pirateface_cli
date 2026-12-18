"""plan_cache judges a real (non-symlink) snapshot file by its bytes, not only its name."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pirateface.seed.cache import plan_cache


def _blob_id(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _cache_dir(directory, config_bytes):
    """A one-repo HF cache whose snapshot holds a real config.json (no symlinks)."""
    snap = Path(directory) / "models--org--model" / "snapshots" / "rev"
    snap.mkdir(parents=True)
    (snap / "config.json").write_bytes(config_bytes)
    return snap


class PlanCache(unittest.TestCase):
    def _plan(self, directory, blob_id):
        licenses = {"licenses": [{"id": "-", "hfNames": [], "requiredFile": None}], "repoLicenses": []}
        with (
            mock.patch("huggingface_hub.constants.HF_HUB_CACHE", str(directory)),
            mock.patch(
                "pirateface.seed.cache.hub.model",
                return_value=("a" * 40, {}, {"config.json": (blob_id, False)}, False, False),
            ),
            mock.patch("pirateface.seed.cache.hub.licenses_or_fail", return_value=licenses),
            mock.patch("pirateface.seed.cache.api.lookup_soft", return_value=None),
        ):
            return list(plan_cache())

    def test_a_matching_real_file_passes_the_differ_check(self):
        with tempfile.TemporaryDirectory() as directory:
            data = b'{"model_type": "llama"}'
            _cache_dir(directory, data)
            row = self._plan(directory, _blob_id(data))[0]
            # It got past the differ check: the skip reason is the unreachable site, not the file.
            self.assertIn("could not reach Pirate Face", row.why)

    def test_a_modified_real_file_is_caught_by_its_git_blob_sha1(self):
        with tempfile.TemporaryDirectory() as directory:
            data = b'{"model_type": "llama"}'
            _cache_dir(directory, data + b"tampered")
            # Hugging Face still names the original bytes' blob id.
            row = self._plan(directory, _blob_id(data))[0]
            self.assertIn("differ from Hugging Face", row.why)
