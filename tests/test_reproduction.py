"""Input reconstruction and tampering checks; never train or load model weights."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from research.reproduce import BUNDLE, ROOT, materialize, reconstruct


class ReproductionTests(unittest.TestCase):
    def test_public_input_hashes_match_recorded_training(self):
        manifest = json.loads((BUNDLE / 'manifest.json').read_text())
        original = json.loads((ROOT / 'artifacts/development-v1/minilm/provenance.json').read_text())
        self.assertEqual(manifest['expected_input_file_sha256'], original['input_file_sha256'])
        for name, expected in manifest['files'].items():
            self.assertEqual(hashlib.sha256((BUNDLE / name).read_bytes()).hexdigest(), expected)
        suggestions = json.loads((BUNDLE / 'llm-assisted-suggestions.json').read_text())
        self.assertIs(suggestions['human_attestation'], False)
        self.assertIs(suggestions['independent_attestation'], False)

    def test_tampered_annotation_refused_before_reading_corpus_or_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); bundle = root / 'bundle'
            shutil.copytree(BUNDLE, bundle)
            with (bundle / 'llm-assisted-suggestions.json').open('ab') as stream:
                stream.write(b' ')
            output = root / 'output'
            with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                materialize('NOT_READ', 'NOT_READ', output, bundle=bundle)
            self.assertFalse(output.exists())

    def test_existing_directory_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch('research.reproduce.reconstruct') as build:
                with self.assertRaisesRegex(ValueError, 'fresh output'):
                    materialize('NOT_READ', 'NOT_READ', temp)
                build.assert_not_called()

    @unittest.skipUnless((ROOT / 'data/raw/mcpcorpus_servers.json').exists(), 'Fetch pinned corpus for reconstruction check')
    def test_real_regeneration_matches_all_original_inputs_and_allocation(self):
        inputs, report = reconstruct(ROOT / 'data/raw/mcpcorpus_servers.json', ROOT / 'data/raw/manifest.json')
        self.assertEqual(report['status'], 'INPUTS_VERIFIED_NOT_TRAINED')
        self.assertEqual(report['partition_sizes'], {'train': 55, 'validation': 13})
        self.assertEqual(report['boundaries'], 68)
        self.assertEqual(set(inputs), {'dataset', 'splits', 'historical', 'llm_suggestions', 'blind_form'})
        self.assertIn(b'\r\n', inputs['historical'])
        self.assertNotIn(b'\r\n', inputs['blind_form'])
        self.assertEqual(report['final_test'], 'NOT ACCESSED')


if __name__ == '__main__':
    unittest.main()
