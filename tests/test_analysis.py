import math
import unittest

import analysis


def click_track(bpm: float, seconds: float, sample_rate: int) -> list[float]:
    samples = [0.0] * int(seconds * sample_rate)
    period = 60.0 / bpm
    attack = int(0.02 * sample_rate)
    step = 0
    while step * period < seconds:
        start = int(step * period * sample_rate)
        for offset in range(min(attack, len(samples) - start)):
            samples[start + offset] = 0.8 * math.exp(-offset / (attack / 4))
        step += 1
    return samples


class AnalysisTests(unittest.TestCase):
    def test_detects_a_click_track_tempo(self):
        bpm, confidence = analysis.estimate_bpm(click_track(120, 20, analysis.SAMPLE_RATE))
        self.assertAlmostEqual(bpm, 120, delta=3)
        self.assertGreater(confidence, 0.15)

    def test_silence_has_no_tempo(self):
        bpm, confidence = analysis.estimate_bpm([0.0] * analysis.SAMPLE_RATE * 5)
        self.assertEqual(bpm, 0.0)
        self.assertEqual(confidence, 0.0)

    def test_sine_reads_a_tone_with_brightness(self):
        rate = analysis.SAMPLE_RATE
        samples = [0.4 * math.sin(2 * math.pi * 440 * i / rate) for i in range(rate * 3)]
        brightness, key, confidence = analysis.spectral_features(samples)
        self.assertGreater(brightness, 0.05)
        self.assertLess(brightness, 0.5)
        self.assertTrue(key is None or key.startswith("A"))
        self.assertGreaterEqual(confidence, 0.0)

    def test_cache_key_ignores_case_and_accents(self):
        self.assertEqual(
            analysis.cache_key("Beyoncé", "Halo", 260000),
            analysis.cache_key("beyonce", "halo", 260400),
        )

    def test_normalize_strips_accents(self):
        self.assertEqual(analysis.normalize("  Rosalía  "), "rosalia")


if __name__ == "__main__":
    unittest.main()
