"""hypr/monitors.lua keeps nwg-displays rotation and VRR option lines."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HARNESS = '''hl = { monitor = function(m)
  local keys = {} for k in pairs(m) do keys[#keys+1]=k end table.sort(keys)
  local out = {} for _,k in ipairs(keys) do out[#out+1]=k.."="..tostring(m[k]) end
  print(table.concat(out, " "))
end }
dofile(arg[1])
'''


@unittest.skipUnless(shutil.which("lua"), "lua is not installed")
class MonitorsLuaTests(unittest.TestCase):
    def load(self, conf):
        with tempfile.TemporaryDirectory() as temp:
            hypr = Path(temp) / "hypr"
            hypr.mkdir()
            (hypr / "monitors.conf").write_text(conf)
            harness = Path(temp) / "harness.lua"
            harness.write_text(HARNESS)
            result = subprocess.run(["lua", str(harness), str(ROOT / "hypr/monitors.lua")],
                                    capture_output=True, text=True, check=True,
                                    env=dict(os.environ, XDG_CONFIG_HOME=temp))
            return result.stdout.splitlines()

    def test_nwg_displays_transform_line_merges_into_its_output(self):
        lines = self.load(
            "monitor=HDMI-A-1,1920x1080@60.0,0x0,1.0,vrr,0\n"
            "monitor=HDMI-A-1,transform,1\n"
            "monitor=DP-2,2560x1440@240.0,1080x235,1.0,vrr,0\n")
        self.assertEqual(lines, [
            "mode=1920x1080@60.0 output=HDMI-A-1 position=0x0 scale=1.0 transform=1 vrr=0",
            "mode=2560x1440@240.0 output=DP-2 position=1080x235 scale=1.0 vrr=0",
        ])

    def test_disable_and_fallback(self):
        self.assertEqual(self.load("monitor=eDP-1,disable\n"), ["disabled=true output=eDP-1"])
        self.assertEqual(self.load(""), ["mode=preferred output= position=auto scale=1.0"])


if __name__ == "__main__":
    unittest.main()
