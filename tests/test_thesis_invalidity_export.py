"""Regression coverage for separating technical failures from design profiles."""
import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "thesis_export", ROOT / "tesis/scripts/export_contract_v3_plot_data.py")
export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export)


def make_row(failures=()):
    config = {name: {"active": True, "value": name not in failures}
              for name in export.GENERATION_CONFIG_FLAGS}
    structure = {name: {"active": True, "value": name not in failures}
                 for name in export.TECHNICAL_STRUCTURE_FLAGS}
    return {
        "algorithm": "bsp_baseline", "map_size": "50", "seed": "0",
        "generated": "1", "valid_config": str(int(all(f["value"] for f in config.values()))),
        "valid_structure": str(int(all(f["value"] for f in structure.values()))),
        "valid_technical": str(int(not failures)),
        "config_flags": json.dumps(config), "technical_structure_flags": json.dumps(structure),
        "valid_c8": "0", "layout_profile_flags": json.dumps({
            "structure_nested_requirement": {"active": True, "value": False}}),
    }


class ThesisInvalidityExportTests(unittest.TestCase):
    def test_quality_and_layout_failures_do_not_invalidate_technical_result(self):
        self.assertEqual(export.invalidity_category(make_row()), "valid")

    def test_disconnection_does_not_depend_on_quality_or_nested_profile(self):
        for quality in ("0", "1"):
            for nested in (False, True):
                with self.subTest(quality=quality, nested=nested):
                    row = make_row(("structure_connected",))
                    row["valid_c8"] = quality
                    row["layout_profile_flags"] = json.dumps({
                        "structure_nested_requirement": {"active": True, "value": nested}})
                    self.assertEqual(export.invalidity_category(row), "disconnected_only")

    def test_other_config_and_structure_failures_preserve_diagnostics(self):
        for failures in [("structure_within_map",), ("config_door_compatible",),
                         ("structure_connected", "structure_door_clearance")]:
            with self.subTest(failures=failures):
                row = make_row(failures)
                self.assertEqual(export.invalidity_category(row), "other_invalid")
                self.assertEqual(export.technical_failures(row), sorted(failures))

    def test_inactive_flag_is_not_a_failure(self):
        row = make_row()
        flags = json.loads(row["technical_structure_flags"])
        flags["structure_door_clearance"] = {"active": False, "value": None}
        row["technical_structure_flags"] = json.dumps(flags)
        self.assertEqual(export.invalidity_category(row), "valid")

    def test_missing_malformed_null_and_contradictory_inputs_fail_explicitly(self):
        variants = []
        for field, value in [("technical_structure_flags", "{"),
                             ("config_flags", "{}"), ("valid_technical", "1.5"),
                             ("generated", ""), ("valid_structure", "0")]:
            row = make_row(); row[field] = value; variants.append(row)
        row = make_row(); del row["technical_structure_flags"]; variants.append(row)
        row = make_row()
        flags = json.loads(row["technical_structure_flags"])
        flags["structure_connected"]["value"] = None
        row["technical_structure_flags"] = json.dumps(flags); variants.append(row)
        row = make_row(("structure_connected",)); row["valid_technical"] = "1"; variants.append(row)
        for row in variants:
            with self.subTest(row=row):
                with self.assertRaises(ValueError): export.invalidity_category(row)

    def test_official_six_groups_and_exported_diagnostics(self):
        rows = export.read_rows(export.DEFAULT_INPUT)
        export.validate_design(rows, 100)
        expected = {
            ("bsp_baseline", "50"): (67, 33, 0), ("bsp_baseline", "80"): (8, 92, 0),
            ("partition_pack", "50"): (100, 0, 0), ("partition_pack", "80"): (76, 24, 0),
            ("shape_grammar", "50"): (99, 1, 0), ("shape_grammar", "80"): (95, 5, 0),
        }
        with tempfile.TemporaryDirectory() as d:
            export.export_invalidity(rows, Path(d))
            with (Path(d) / "invalidity_plot.csv").open(encoding="utf-8", newline="") as f:
                output = list(csv.DictReader(f))
            for key, counts in expected.items():
                group = {r["category"]: int(r["count"]) for r in output
                         if (r["algorithm"], r["map_size"]) == key}
                self.assertEqual(tuple(group[c] for c, _ in export.INVALIDITY_CATEGORIES), counts)
            with (Path(d) / "invalidity_diagnostics.csv").open(encoding="utf-8", newline="") as f:
                diagnostics = list(csv.DictReader(f))
            self.assertEqual(len(diagnostics), 155)
            self.assertTrue(all(json.loads(r["technical_failures"]) == ["structure_connected"]
                                for r in diagnostics))

    def test_export_keeps_other_technical_causes_instead_of_dropping_rows(self):
        rows = export.read_rows(export.DEFAULT_INPUT)
        row = make_row(("config_door_compatible",))
        rows[0] = row
        with tempfile.TemporaryDirectory() as d:
            export.export_invalidity(rows, Path(d))
            with (Path(d) / "invalidity_diagnostics.csv").open(encoding="utf-8", newline="") as f:
                diagnostics = list(csv.DictReader(f))
            record = next(r for r in diagnostics if r["algorithm"] == row["algorithm"]
                          and r["map_size"] == "50" and r["seed"] == "0")
            self.assertEqual(record["category"], "other_invalid")
            self.assertEqual(json.loads(record["technical_failures"]), ["config_door_compatible"])

    def test_renderer_rejects_obsolete_and_inconsistent_tables(self):
        renderer_spec = importlib.util.spec_from_file_location(
            "thesis_renderer", ROOT / "tesis/scripts/render_thesis_figures.py")
        renderer = importlib.util.module_from_spec(renderer_spec)
        renderer_spec.loader.exec_module(renderer)
        rows = export.read_rows(export.DEFAULT_INPUT)
        with tempfile.TemporaryDirectory() as d:
            target = Path(d)
            export.export_invalidity(rows, target)
            table = renderer.pd.read_csv(target / "invalidity_plot.csv")
            table.loc[table["category"] == "disconnected_only", "category"] = "disconnect_only"
            table.to_csv(target / "invalidity_plot.csv", index=False)
            with self.assertRaises(ValueError): renderer.plot_invalidity_stacked(target, target)
            export.export_invalidity(rows, target)
            table = renderer.pd.read_csv(target / "invalidity_plot.csv")
            table.loc[0, "rate"] = 0.1
            table.to_csv(target / "invalidity_plot.csv", index=False)
            with self.assertRaises(ValueError): renderer.plot_invalidity_stacked(target, target)


if __name__ == "__main__":
    unittest.main()
