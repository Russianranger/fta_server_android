import ast
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import tempfile
import unittest
from unittest.mock import patch

from world_authoring.cave_render import (
    _prepare_wmo_overrides, _wmo_material_bindings, _wmo_override_items, prepare_cave_treatment)


def chunk(name, payload):
    return name[::-1].encode("ascii") + struct.pack("<I", len(payload)) + payload


class WMOSurfaceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.lab = self.root / "cave-lab"
        self.lab.mkdir()
        self.texture = self.lab / "authored.png"
        self.texture.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" +
                                 struct.pack(">2I", 32, 32) + bytes(9))
        self.override = {"texture_local_path": str(self.texture),
                         "sha256": hashlib.sha256(self.texture.read_bytes()).hexdigest(),
                         "recipe_id": "independent-art-recipe"}
        self.momt = bytes(64)
        self.wmo = chunk("MOMT", self.momt) + chunk("MOTX", b"native-beam.blp\0")
        self.source = self.root / "source.wmo"
        self.source.write_bytes(self.wmo)
        self.native = self.root / "native-beam.blp"
        self.native.write_bytes(b"unchanged native texture")
        self.scene = {"assets": [{"id": "source-cave", "local_path": str(self.source)}],
                      "cave_geometry_evidence_id": "source-cave",
                      "texture_paths": {"native-beam.blp": str(self.native)}}
        self.authoring_root = patch("world_authoring.cave_render.AUTHORING_ROOT", self.root)
        self.authoring_root.start()
        self.addCleanup(self.authoring_root.stop)
        worker_path = Path(__file__).resolve().parents[1] / "world_authoring/blender_worker.py"
        nodes = [node for node in ast.parse(worker_path.read_bytes()).body
                 if isinstance(node, ast.FunctionDef) and node.name in ("uv_parameters", "wmo_override_items")]
        self.worker = {"math": math, "re": re}
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(worker_path), "exec"), self.worker)

    def test_native_material_binding_is_read_from_momt_not_filename_guess(self):
        self.assertEqual(_wmo_material_bindings(self.wmo), {0: "native-beam.blp"})
        with self.assertRaisesRegex(ValueError, "exceeds MOTX"):
            _wmo_material_bindings(chunk("MOMT", bytes(12) + struct.pack("<I", 400) + bytes(48)) +
                                   chunk("MOTX", b"native.blp\0"))

    def test_map_and_list_preserve_recipe_metadata(self):
        for function in (_wmo_override_items, self.worker["wmo_override_items"]):
            row = function({"0": self.override})["0"]
            self.assertEqual(row, function([{**self.override, "material_id": 0}])["0"])
            self.assertEqual(row["recipe_id"], "independent-art-recipe")

    def test_duplicate_noncanonical_and_boolean_selectors_are_rejected(self):
        for function in (_wmo_override_items, self.worker["wmo_override_items"]):
            for value in ({"00": self.override}, {True: self.override}, {"255": self.override},
                          [{**self.override, "material_id": 0}] * 2,
                          {"0": {**self.override, "material_id": 1}}):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    function(value)

    def test_selector_must_exist_in_actual_cave(self):
        with self.assertRaisesRegex(ValueError, "absent"):
            _prepare_wmo_overrides(self.scene, self.lab, {"1": self.override})

    def test_expected_native_diffuse_prevents_wrong_surface_binding(self):
        with self.assertRaisesRegex(ValueError, "native binding"):
            _prepare_wmo_overrides(self.scene, self.lab,
                                   {"0": {**self.override, "source_diffuse_member": "native-rock.blp"}})

    def test_native_diffuse_hash_mismatch_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "native texture"):
            _prepare_wmo_overrides(self.scene, self.lab,
                                   {"0": {**self.override, "source_diffuse_sha256": "0" * 64}})

    def test_expected_native_diffuse_hash_accepts_uppercase_hex(self):
        expected = hashlib.sha256(self.native.read_bytes()).hexdigest().upper()
        _prepare_wmo_overrides(self.scene, self.lab, {"0": {**self.override, "source_diffuse_sha256": expected}})
        self.assertEqual(self.scene["wmo_material_overrides"]["0"]["source_diffuse_sha256"], expected)

    def test_authored_diffuse_hash_mismatch_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "expected SHA256"):
            _prepare_wmo_overrides(self.scene, self.lab, {"0": {**self.override, "sha256": "0" * 64}})

    def test_surface_uv_transform_must_be_finite_and_nonsingular(self):
        for uv in ({"scale": [0, 1]}, {"offset": [float("nan"), 0]}, {"rotation": 90}):
            row = {"0": {**self.override, "uv_transform": uv}}
            for function in (lambda: _prepare_wmo_overrides(deepcopy(self.scene), self.lab, row),
                             lambda: self.worker["wmo_override_items"](row)):
                with self.subTest(uv=uv), self.assertRaises(ValueError):
                    function()

    def test_preparation_snapshots_authored_bytes_without_replacing_native(self):
        source_sha = hashlib.sha256(self.source.read_bytes()).hexdigest()
        native_sha = hashlib.sha256(self.native.read_bytes()).hexdigest()
        _prepare_wmo_overrides(self.scene, self.lab, {"0": self.override})
        row = self.scene["wmo_material_overrides"]["0"]
        self.assertNotEqual(Path(row["texture_local_path"]), self.texture)
        self.assertEqual(Path(row["texture_local_path"]).read_bytes(), self.texture.read_bytes())
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), source_sha)
        self.assertEqual(hashlib.sha256(self.native.read_bytes()).hexdigest(), native_sha)
        self.assertEqual(self.scene["texture_paths"], {"native-beam.blp": str(self.native)})
        self.assertEqual(row["recipe_id"], self.override["recipe_id"])
        self.assertEqual(row["source_diffuse_member"], "native-beam.blp")
        self.assertEqual(len(self.scene["derived_sources"]), 1)

    def test_global_tint_cannot_recolor_unselected_rock_alongside_overrides(self):
        baseline = deepcopy(self.scene)
        baseline.update({"camera_rig": "cave_interior", "archive_precedence": [], "budgets": {},
            "missing": [], "limitations": [], "asset_sources": [
                {"local_path": str(self.source), "source": {"member_path": "source.wmo"}}]})
        path = self.root / "baseline.json"
        path.write_text(json.dumps(baseline), encoding="utf-8")
        reader = type("Reader", (), {"archive_paths": []})()
        with patch("world_authoring.render_blender.AUTHORING_ROOT", self.root):
            with self.assertRaisesRegex(ValueError, "unselected rock"):
                prepare_cave_treatment(path, reader, self.lab / "treatment", [],
                    material_treatment={"cave_tint": [.5, .5, .5]}, wmo_material_overrides={"0": self.override})


if __name__ == "__main__":
    unittest.main()
