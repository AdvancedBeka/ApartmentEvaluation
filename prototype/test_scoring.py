import unittest

from scoring import evaluate_control_set, evaluate_profile, missing_rooms


class ScoringTest(unittest.TestCase):
    def test_control_scenarios_match_nirm03(self):
        expected = {
            "Тёмная ванная со смазом": ("2,68", "Переснять", "T"),
            "Светлая гостиная, полный обзор": ("4,59", "Допустить", "K"),
            "Кухня с пересветом окна": ("3,32", "Доработать", "T"),
            "Спальня с визуальным беспорядком": ("2,83", "Переснять", "S"),
            "Коридор с завалом вертикалей": ("2,98", "Переснять", "K"),
            "Эстетичный, но пустой фрагмент": ("3,60", "Доработать", "S"),
        }
        got = {item["name"]: item for item in evaluate_control_set()}
        self.assertEqual(set(got), set(expected))
        for name, (index, decision, factor) in expected.items():
            self.assertEqual(got[name]["q"], index, name)
            self.assertEqual(got[name]["decision"], decision, name)
            self.assertEqual(got[name]["weakest"], factor, name)

    def test_publishable_frame_has_no_correction(self):
        result = evaluate_profile(
            {"T": 4.6, "K": 4.4, "S": 4.7, "A": 4.5, "G": 4.6},
            "гостиная",
        )
        self.assertIn("можно публиковать", result["recommendation"])

    def test_album_requires_three_room_types(self):
        self.assertEqual(missing_rooms(["гостиная", "зал"]), ["кухня", "санузел"])
        self.assertEqual(missing_rooms(["кухня", "ванная", "living room"]), [])

    def test_scores_are_clamped(self):
        result = evaluate_profile({"T": 9, "K": 0, "S": 3, "A": 3, "G": 3})
        self.assertEqual(result["scores"]["T"], "5,0")
        self.assertEqual(result["scores"]["K"], "1,0")


if __name__ == "__main__":
    unittest.main()
