"""A display layout saved on one machine maps onto the outputs of another."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'voluta'))
import runtime  # noqa: E402

# Stub io.popen with fake DRM status lines, then load the workspace loader.
HARNESS = '''local drm = arg[2]
io.popen = function()
  local lines = {}
  for entry in drm:gmatch("[^;]+") do lines[#lines+1] = entry end
  local i = 0
  return { lines = function() return function() i = i + 1 return lines[i] end end,
           close = function() end }
end
package.path = arg[3] .. "/?.lua;" .. package.path
hl = { workspace_rule = function(r)
  print(tostring(r.workspace) .. " " .. tostring(r.monitor) .. " " .. tostring(r.default))
end }
dofile(arg[1])
'''

LAYOUT = (
    "workspace=1,monitor:HDMI-A-1,default:true\n"
    "workspace=2,monitor:HDMI-A-1\n"
    "workspace=6,monitor:DP-2,default:true\n"
)


def drm(**connectors):
    return ";".join(f"/sys/class/drm/card1-{name.replace('_', '-')} {status}"
                    for name, status in connectors.items())


@unittest.skipUnless(shutil.which("lua"), "lua is not installed")
class WorkspaceRemapTests(unittest.TestCase):
    def load(self, statuses):
        with tempfile.TemporaryDirectory() as temp:
            hypr = Path(temp) / "hypr"
            hypr.mkdir()
            (hypr / "workspaces.conf").write_text(LAYOUT)
            harness = Path(temp) / "harness.lua"
            harness.write_text(HARNESS)
            result = subprocess.run(
                ["lua", str(harness), str(ROOT / "hypr/workspaces.lua"), statuses, str(ROOT / "hypr")],
                capture_output=True, text=True, check=True, env=dict(os.environ, XDG_CONFIG_HOME=temp))
            return result.stdout.splitlines()

    def test_connected_layout_is_unchanged(self):
        self.assertEqual(self.load(drm(HDMI_A_1="connected", DP_2="connected", eDP_1="disconnected")),
                         ["1 HDMI-A-1 true", "2 HDMI-A-1 nil", "6 DP-2 true"])

    def test_missing_connectors_prefer_same_type_then_any_free_output(self):
        self.assertEqual(self.load(drm(HDMI_A_2="connected", DP_2="disconnected", eDP_1="connected")),
                         ["1 HDMI-A-2 true", "2 HDMI-A-2 nil", "6 eDP-1 true"])

    def test_first_picks_first_connected_pinned_output(self):
        script = ('local c = dofile(arg[1] .. "/connectors.lua") '
                  'print(c.first({"DP-2", "eDP-1"}), c.first("DP-2"), c.first(nil))')
        stub = HARNESS.split("package.path")[0]
        with tempfile.TemporaryDirectory() as temp:
            harness = Path(temp) / "first.lua"
            harness.write_text(stub + script)
            result = subprocess.run(["lua", str(harness), str(ROOT / "hypr"),
                                     drm(DP_2="disconnected", eDP_1="connected")],
                                    capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.split(), ["eDP-1", "nil", "nil"])

    def test_unknown_drm_keeps_configured_names(self):
        self.assertEqual(self.load(""), ["1 HDMI-A-1 true", "2 HDMI-A-1 nil", "6 DP-2 true"])


class WaybarOutputTests(unittest.TestCase):
    def test_pin_applies_only_while_connected(self):
        with tempfile.TemporaryDirectory() as temp:
            for name, status in (("card1-DP-2", "disconnected"), ("card1-eDP-1", "connected"),
                                 ("card0-HDMI-A-2", "connected")):
                (Path(temp) / name).mkdir()
                (Path(temp) / name / "status").write_text(status + "\n")
            with mock.patch.object(runtime, "DRM", Path(temp)):
                self.assertFalse(runtime.connector_present("DP-2"))
                self.assertTrue(runtime.connector_present("HDMI-A-2"))
                self.assertFalse(runtime.connector_present("HDMI-A-1"))
            with mock.patch.object(runtime, "DRM", Path(temp) / "absent"):
                self.assertTrue(runtime.connector_present("DP-2"))

    def test_preference_list_picks_first_connected(self):
        with tempfile.TemporaryDirectory() as temp:
            for name, status in (("card1-DP-2", "disconnected"), ("card1-eDP-1", "connected")):
                (Path(temp) / name).mkdir()
                (Path(temp) / name / "status").write_text(status + "\n")
            with mock.patch.object(runtime, "DRM", Path(temp)):
                self.assertEqual(runtime.waybar_output(["DP-2", "eDP-1"]), "eDP-1")
                self.assertEqual(runtime.waybar_output("eDP-1"), "eDP-1")
                self.assertIsNone(runtime.waybar_output(["DP-2", "HDMI-A-1"]))
                self.assertIsNone(runtime.waybar_output(None))


if __name__ == "__main__":
    unittest.main()
