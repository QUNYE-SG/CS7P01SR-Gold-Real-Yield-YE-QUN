"""Offline checks for the frozen assessment path (not the legacy live updater)."""
import hashlib
import tempfile
from pathlib import Path
import unittest

from analysis import load_data, candidate_indices, classify_correlation, deduplicate
from build_top2_package import calculate_rankings
from reproduce import ROOT, DATA_SHA256, validate_snapshot, verify_historical, verify_metrics, verify_uncertainty
from svr_experiment import PARAMS, PRICE_FEATURES, YIELD_FEATURES


class AssessmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ROOT / 'dissertation_frozen.csv'
        cls.rows = load_data(cls.data)

    def test_snapshot_identity(self):
        self.assertEqual(len(validate_snapshot(self.data)), 2863)
        self.assertEqual(hashlib.sha256(self.data.read_bytes()).hexdigest(), DATA_SHA256)

    def test_missing_data_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'missing'):
                validate_snapshot(Path(directory) / 'absent.csv')

    def test_tampered_data_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'changed.csv'
            path.write_bytes(self.data.read_bytes() + b'\n')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                validate_snapshot(path)

    def test_frozen_ab_and_spacing(self):
        candidates = candidate_indices(self.rows)
        self.assertEqual(len(candidates), 948)
        common = [i for i in deduplicate(candidates) if i <= len(self.rows) - 11]
        self.assertEqual(len(common), 330)
        self.assertTrue(all(b-a >= 5 for a, b in zip(common, common[1:])))

    def test_all_twenty_historical_results(self):
        rankings, _, meta = calculate_rankings(self.rows)
        self.assertEqual(verify_historical(rankings, ROOT / 'expected_historical_20.csv'), 20)
        self.assertEqual(meta['group_counts'], dict(positive=16, negative=31, non_extreme=283, unavailable=0))

    def test_correlation_boundaries(self):
        self.assertEqual(classify_correlation(.8), 'positive')
        self.assertEqual(classify_correlation(-.8), 'negative')
        self.assertEqual(classify_correlation(.799), 'non_extreme')

    def test_fixed_svr_protocol(self):
        self.assertEqual(len(PRICE_FEATURES), 7)
        self.assertEqual(len(YIELD_FEATURES), 3)
        self.assertEqual((PARAMS['kernel'], PARAMS['C'], PARAMS['epsilon']), ('rbf', 1.0, .1))

    def test_reference_schema(self):
        self.assertEqual(verify_metrics(ROOT / 'expected_svr_metrics.csv', ROOT / 'expected_svr_metrics.csv'), 152)
        self.assertEqual(verify_uncertainty(ROOT / 'expected_uncertainty.json', ROOT / 'expected_uncertainty.json'), 6)


if __name__ == '__main__':
    unittest.main()
