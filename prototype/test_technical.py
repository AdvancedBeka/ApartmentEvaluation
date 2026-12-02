import unittest

import numpy as np

from technical import analyze_technical


class TechnicalTest(unittest.TestCase):
    def test_dark_frame_scores_below_bright_frame(self):
        dark = np.zeros((480, 640, 3), dtype=np.uint8)
        bright = np.full((480, 640, 3), 180, dtype=np.uint8)
        # Лёгкая текстура, чтобы кадр не был идеально пустым по шуму.
        bright[::8, :, :] = 210
        dark_score = analyze_technical(dark)["T_exposure"]
        bright_score = analyze_technical(bright)["T_exposure"]
        self.assertLess(dark_score, 2.5)
        self.assertGreater(bright_score, dark_score)

    def test_sharp_pattern_beats_flat_field_on_sharpness(self):
        flat = np.full((480, 640, 3), 140, dtype=np.uint8)
        sharp = np.zeros((480, 640, 3), dtype=np.uint8)
        sharp[:, ::12, :] = 255
        self.assertGreater(
            analyze_technical(sharp)["sharpness_var"],
            analyze_technical(flat)["sharpness_var"],
        )


if __name__ == "__main__":
    unittest.main()
