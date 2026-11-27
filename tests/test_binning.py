import unittest

import numpy as np

from agenticlat.binning import choose_n, make_bins


class BinningTests(unittest.TestCase):
    def assert_partition(self, times, bins, n_min):
        self.assertTrue(bins)
        t = np.asarray(times)
        membership = np.array([(t > a) & (t <= b) for a, b in bins])
        np.testing.assert_array_equal(membership.sum(axis=0), np.ones(len(t), dtype=int))
        self.assertTrue(np.all(membership.sum(axis=1) >= n_min), membership.sum(axis=1))
        for a, b in bins:
            self.assertLess(a, b)
        for previous, following in zip(bins, bins[1:]):
            self.assertEqual(previous[1], following[0])

    def test_both_schemes_partition_unsorted_photons(self):
        t = np.geomspace(1, 1000, 37)[::-1]
        for scheme in ('log_merge', 'photons'):
            with self.subTest(scheme=scheme):
                bins = make_bins(t, 5, scheme, span=[0, 1100])
                self.assert_partition(t, bins, 5)

    def test_short_remainder_joins_previous_bin(self):
        t = np.arange(1., 9.)
        for scheme in ('log_merge', 'photons'):
            with self.subTest(scheme=scheme):
                bins = make_bins(t, 3, scheme, per_decade=1000)
                self.assert_partition(t, bins, 3)
                counts = [np.count_nonzero((t > a) & (t <= b)) for a, b in bins]
                self.assertEqual(counts, [3, 5])

    def test_fewer_than_minimum_yields_no_bins(self):
        for scheme in ('log_merge', 'photons'):
            self.assertEqual(make_bins([1, 2], 3, scheme), [])

    def test_exact_minimum_yields_one_bin(self):
        for scheme in ('log_merge', 'photons'):
            bins = make_bins([1, 2, 3], 3, scheme)
            self.assertEqual(len(bins), 1)
            self.assert_partition([1, 2, 3], bins, 3)

    def test_tied_photons_are_not_split_at_a_cut(self):
        t = [1, 2, 3, 3, 3, 3, 4, 5, 6]
        for scheme in ('log_merge', 'photons'):
            with self.subTest(scheme=scheme):
                self.assert_partition(t, make_bins(t, 3, scheme), 3)

    def test_log_grid_boundary_uses_right_closed_counts(self):
        # Exact grid edges are 1, 10, 100, 1000. The final cell must not lose
        # its photon at 100 when applying the pipeline's (start, stop] rule.
        t = [1.001, 2, 3, 10, 20, 30, 100, 200, 999.999]
        self.assert_partition(t, make_bins(t, 3, 'log_merge', per_decade=1, span=[1, 1000]), 3)

    def test_choose_n_thresholds(self):
        for count, expected in ((99, 3), (100, 5), (299, 5), (300, 10)):
            with self.subTest(count=count):
                self.assertEqual(choose_n(count, 'auto'), expected)

    def test_explicit_minimum_kept(self):
        for count in (0, 99, 300, 1000):
            self.assertEqual(choose_n(count, 7), 7)
