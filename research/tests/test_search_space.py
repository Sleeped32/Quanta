from dataclasses import replace
from itertools import islice
import unittest

from quanta_research.experiment import Experiment
from quanta_research.search_space import parse_search_space


class SearchSpaceTests(unittest.TestCase):
    def test_exact_integer_space_and_constraint_order(self):
        source = {
            "version": 1,
            "parameters": {"stop_bps": {"min": 10, "max": 30, "step": 10}, "target_bps": {"values": [30, 20]}},
            "constraints": [{"left": "stop_bps", "op": "<", "right": "target_bps"}],
        }
        space = parse_search_space(source)
        preview = space.preview()
        self.assertEqual((preview["combinations"], preview["eligible"]), (6, 3))
        self.assertEqual(preview["first"], {"stop_bps": 10, "target_bps": 20})
        valid = [replace(Experiment("a" * 64, "10"), **values) for values in space.candidates()]
        self.assertEqual([(run.stop_bps, run.target_bps) for run in valid], [(10, 20), (10, 30), (20, 30)])
        reordered = parse_search_space({**source, "parameters": {
            "target_bps": {"values": [20, 30]}, "stop_bps": {"values": [30, 20, 10]},
        }})
        self.assertEqual(preview["spaceId"], reordered.preview()["spaceId"])

    def test_rejects_malformed_domains_unbounded_spaces_and_bad_constraint_references(self):
        for parameters in (
            {"period": {"values": [True]}}, {"period": {"values": [1, 1]}},
            {"period": {"min": 1, "max": 100, "step": 0}}, {"period": {"values": [501]}},
            {"arbitrary_path": {"values": [1]}},
            {"fee_bps": {"min": 0, "max": 9999, "step": 1}, "slippage_bps": {"min": 0, "max": 9999, "step": 1}},
        ):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                parse_search_space({"version": 1, "parameters": parameters})
        for right in ("missing", False):
            with self.assertRaises(ValueError):
                parse_search_space({"version": 1, "parameters": {"period": {"values": [2]}},
                                    "constraints": [{"left": "period", "op": "<", "right": right}]})

    def test_empty_feasible_region_and_inclusive_bounded_steps(self):
        space = parse_search_space({"version": 1, "parameters": {"period": {"min": 2, "max": 9, "step": 3}},
                                    "constraints": [{"left": "period", "op": "<", "right": 2}]})
        self.assertEqual(space.preview()["eligible"], 0)
        self.assertIsNone(space.preview()["first"])
        valid = parse_search_space({"version": 1, "parameters": {"period": {"min": 2, "max": 9, "step": 3}}})
        self.assertEqual([row["period"] for row in islice(valid.candidates(), 4)], [2, 5, 8])
