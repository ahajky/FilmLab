import unittest
from fractions import Fraction
from random import Random

from filmlab.histogram import (
    apply_lut, blend, cdf, histogram, match_grayscale, quantize_u8, specification_lut,
)


class HistogramTests(unittest.TestCase):
    def test_counts_and_cdf(self):
        counts = histogram([0, 0, 64, 128])
        self.assertEqual(sum(counts), 4)
        self.assertEqual([counts[i] for i in [0, 64, 128]], [2, 1, 1])
        cumulative = cdf(counts)
        self.assertEqual([cumulative[i] for i in [0, 63, 64, 127, 128, 255]], [.5, .5, .75, .75, 1, 1])
        self.assertTrue(all(a <= b for a, b in zip(cumulative, cumulative[1:])))

    def test_hand_calculation_and_plateaus(self):
        result = match_grayscale([0, 0, 64, 128], [10, 20, 20, 200])
        self.assertEqual(result['matched'], (20, 20, 20, 200))
        self.assertEqual([result['lut'][i] for i in [0, 63, 64, 127, 128, 255]], [20, 20, 20, 20, 200, 200])
        self.assertEqual(result['source_cdf'][0], .5)
        self.assertEqual(result['target_cdf'][10], .25)
        self.assertEqual(result['target_cdf'][20], .75)

    def test_zero_source_probability_uses_target_support(self):
        result = match_grayscale([80, 80], [10, 20])
        self.assertEqual(result['lut'][:80], (10,) * 80)
        self.assertEqual(result['matched'], (20, 20))

    def test_constant_source_cannot_split_mass(self):
        result = match_grayscale([80] * 4, [0, 64, 128, 255])
        self.assertEqual(result['output'], (255,) * 4)
        self.assertNotEqual(histogram(result['output']), result['target_counts'])

    def test_constant_target(self):
        self.assertEqual(match_grayscale([0, 64, 128, 255], [90] * 3)['output'], (90,) * 4)

    def test_self_match_occupied_levels(self):
        pixels = [10, 10, 100, 255]
        self.assertEqual(match_grayscale(pixels, pixels)['output'], tuple(pixels))

    def test_different_sample_sizes(self):
        self.assertEqual(match_grayscale([0, 128, 255], [10, 20, 20, 30])['output'], (20, 20, 30))

    def test_exact_fraction_oracle(self):
        # Independent empirical quantile oracle: sort samples and select ranks,
        # without the implementation's histogram search or cross-products.
        rng = Random(42)
        for _ in range(80):
            source = [rng.randrange(256) for _ in range(rng.randrange(1, 40))]
            target = [rng.randrange(256) for _ in range(rng.randrange(1, 40))]
            ordered = sorted(target)
            expected = []
            for x in source:
                probability = Fraction(sum(s <= x for s in source), len(source))
                expected.append(next(t for j, t in enumerate(ordered, 1) if Fraction(j, len(target)) >= probability))
            result = match_grayscale(source, target)
            self.assertEqual(result['matched'], tuple(expected))
            lut = result['lut']
            self.assertTrue(all(0 <= x <= 255 for x in lut))
            self.assertTrue(all(a <= b for a, b in zip(lut, lut[1:])))

    def test_alpha_sweep_and_endpoints(self):
        source, target = [0, 0, 64, 128], [10, 20, 20, 200]
        expected = {
            0: (0, 0, 64, 128), .25: (5, 5, 53, 146),
            .5: (10, 10, 42, 164), .75: (15, 15, 31, 182), 1: (20, 20, 20, 200),
        }
        for alpha, output in expected.items():
            result = match_grayscale(source, target, alpha)
            self.assertEqual(result['output'], output)
        self.assertEqual(blend([0], [1], .25), (.25,))

    def test_rounding_and_clipping(self):
        self.assertEqual(quantize_u8([-.5, .5, 1.5, 2.5, 254.5, 300]), (0, 0, 2, 2, 254, 255))

    def test_invalid_pixels(self):
        for pixels in [[], [-1], [256], [1.0], [True], ['1']]:
            with self.subTest(pixels=pixels), self.assertRaises(ValueError):
                histogram(pixels)

    def test_invalid_counts(self):
        for counts in [[], [1], [0] * 256, [-1] + [1] * 255, [1.] * 256]:
            for operation in [cdf, lambda c: specification_lut(c, [1] * 256), lambda c: specification_lut([1] * 256, c)]:
                with self.subTest(counts=counts[:2]), self.assertRaises(ValueError):
                    operation(counts)

    def test_invalid_alpha(self):
        for alpha in [-.01, 1.01, float('nan'), float('inf'), True, '0.5']:
            with self.subTest(alpha=alpha), self.assertRaises(ValueError):
                match_grayscale([10], [20], alpha)

    def test_invalid_lut_and_blend_lengths(self):
        for lut in [[0], [256] * 256, [-1] * 256]:
            with self.assertRaises(ValueError):
                apply_lut([0], lut)
        with self.assertRaises(ValueError):
            blend([0, 1], [2], .5)

    def test_invalid_quantization(self):
        for values in [[], [float('nan')], [float('inf')], [True], ['1']]:
            with self.assertRaises(ValueError):
                quantize_u8(values)

    def test_no_input_mutation(self):
        source, target = [0, 64, 128], [10, 20, 30]
        match_grayscale(source, target, .5)
        self.assertEqual(source, [0, 64, 128])
        self.assertEqual(target, [10, 20, 30])


if __name__ == '__main__':
    unittest.main()
