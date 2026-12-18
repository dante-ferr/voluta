"""Tab-group colors: accent choice, executable patching, overlay and launcher fallback."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'voluta'))
import brave_groups
import brave_tabs

PALETTE = ['#180518', '#956054', '#5D1D47', '#9E6696', '#984B5D', '#8A9566', '#904428', '#DA8A6D', '#E4BCAD']


def fake_brave(copies=3):
    """A stand-in executable: padding plus `copies` of every recolorable shade."""
    body = b'\x7fELF-fake\x00\x00\x00'  # 12 bytes keeps the entries 4-byte aligned
    for _name, shade in brave_groups.SLOTS:
        body += (bytes.fromhex(shade)[::-1] + b'\xff' + b'\x00\x00\x00\xff') * copies
    return body + b'\x00' + brave_groups.OLD_COLORS_FEATURE.encode() + b'\x00tail'


class Layout:
    def __init__(self, root, palette=PALETTE, copies=3):
        self.root = Path(root)
        self.source = self.root / 'opt'
        self.source.mkdir()
        (self.source / 'brave').write_bytes(fake_brave(copies))
        (self.source / 'brave').chmod(0o755)
        (self.source / 'resources.pak').write_bytes(b'pak')
        self.where = {
            'overlay': self.root / 'data/bin', 'stamp': self.root / 'data/stamp.json',
            'palette': self.root / 'config/palette.json', 'slots': self.root / 'config/group_slots.json',
        }
        self.write_palette(palette)

    def write_palette(self, palette):
        self.where['palette'].parent.mkdir(parents=True, exist_ok=True)
        self.where['palette'].write_text(json.dumps({'colors': palette}))

    def ensure(self):
        return brave_groups.ensure(self.source, self.where)


def lightness(color):
    return brave_groups.to_oklab(color)[0]


class AccentTests(unittest.TestCase):
    def test_accents_are_distinct_legible_and_complete(self):
        chosen = brave_groups.accents(PALETTE)
        self.assertEqual(len(chosen), len(brave_groups.SLOTS))
        self.assertEqual(len(set(chosen)), len(chosen))
        for color in chosen:
            self.assertGreaterEqual(lightness(color), brave_groups.MIN_LIGHTNESS - 0.09)

    def test_accents_keep_the_palette_hue(self):
        (color,) = brave_groups.accents(['#904428'], count=1)
        hue = lambda value: math.atan2(brave_groups.to_oklab(value)[2], brave_groups.to_oklab(value)[1])
        self.assertLess(abs(hue(color) - hue('904428')), 0.12)

    def test_a_grey_palette_leaves_the_browser_stock(self):
        self.assertEqual(brave_groups.accents(['#000000', '#808080', '#FFFFFF']), [])
        self.assertEqual(brave_groups.plan(['#000000', '#808080']), [])

    def test_few_hues_are_stretched_over_all_slots(self):
        chosen = brave_groups.accents(['#904428', '#5D1D47'])
        self.assertEqual(len(set(chosen)), len(brave_groups.SLOTS))


class PatchTests(unittest.TestCase):
    def test_patch_replaces_only_the_chosen_shades(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            executable = layout.ensure()
            patched = executable.read_bytes()
            original = (layout.source / 'brave').read_bytes()
            self.assertEqual(len(patched), len(original))
            self.assertEqual(os.stat(executable).st_mode & 0o777, 0o755)
            for slot in json.loads(layout.where['stamp'].read_text())['slots']:
                self.assertEqual(patched.count(bytes.fromhex(slot['color'])[::-1] + b'\xff'), 3)
            for _name, shade in brave_groups.SLOTS:
                self.assertEqual(patched.count(bytes.fromhex(shade)[::-1] + b'\xff'), 0)
            self.assertTrue(patched.startswith(b'\x7fELF-fake') and patched.endswith(b'tail'))

    def test_implausible_site_counts_refuse_to_patch(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp, copies=1)
            with self.assertRaises(ValueError):
                layout.ensure()
            self.assertFalse(layout.where['overlay'].joinpath('brave').exists())
            self.assertEqual([p.name for p in layout.where['overlay'].glob('.brave-patch-*')], [])

    def test_a_missing_shade_refuses_to_patch(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            (layout.source / 'brave').write_bytes(b'nothing here')
            with self.assertRaises(ValueError):
                layout.ensure()


class FalsePositiveTests(unittest.TestCase):
    def test_bytes_inside_instructions_and_name_tables_are_left_alone(self):
        shade = bytes.fromhex(brave_groups.SLOTS[0][1])[::-1] + b'\xff'
        call = b'\x90\x90\xe8' + shade + b'\x48\x89\xc1'  # call rel32 displacement
        jump = b'\xcc\xcc\xe9' + shade + b'\xcc'
        names = b'\x00' * 8 + shade + b'\x00' * 8  # sorted name table: zeros around
        mov = b'\x41\xbf' + shade  # mov r15d, imm32: a real color
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            (layout.source / 'brave').write_bytes(fake_brave() + call + jump + names + mov)
            patched = layout.ensure().read_bytes()
            self.assertEqual(patched.count(shade), 3, 'call, jump and name table copies stay; the mov is rewritten')
            self.assertIn(call, patched)
            self.assertIn(jump, patched)
            self.assertIn(names, patched)
            self.assertNotIn(mov, patched)


class FeatureFlagTests(unittest.TestCase):
    def test_the_old_color_set_is_forced_and_existing_flags_are_merged(self):
        merged = brave_groups.with_old_group_colors(['--a', '--disable-features=X,Y', '--b', '--disable-features=Z'])
        self.assertEqual(merged, ['--a', '--b', '--disable-features=TabGroupColorRefresh,X,Y,Z'])
        self.assertEqual(brave_groups.with_old_group_colors([]), ['--disable-features=TabGroupColorRefresh'])


class FeatureCheckTests(unittest.TestCase):
    def test_a_browser_without_the_feature_is_reported_on_every_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            (layout.source / 'brave').write_bytes(fake_brave().replace(brave_groups.OLD_COLORS_FEATURE.encode(), b'SomethingElseEntirelyX'))
            first, second = [], []
            executable = brave_groups.ensure(layout.source, layout.where, first.append)
            inode = executable.stat().st_ino
            brave_groups.ensure(layout.source, layout.where, second.append)
            ours = [m for m in first if brave_groups.OLD_COLORS_FEATURE in m]
            self.assertEqual(len(ours), 1)
            self.assertEqual(first, second)
            self.assertEqual(executable.stat().st_ino, inode)

    def test_a_browser_with_the_feature_is_quiet(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            warnings = []
            brave_groups.ensure(layout.source, layout.where, warnings.append)
            self.assertEqual([m for m in warnings if brave_groups.OLD_COLORS_FEATURE in m], [])


class StructStoreTests(unittest.TestCase):
    def test_a_color_stored_into_a_struct_field_is_recolored(self):
        shade = bytes.fromhex(brave_groups.SLOTS[0][1])[::-1] + b'\xff'
        store = b'\x41\xc7\x47\x24' + shade  # movl $shade, 0x24(%r15)
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            (layout.source / 'brave').write_bytes(fake_brave() + store)
            patched = layout.ensure().read_bytes()
            self.assertEqual(patched[-len(store):-4], store[:-4])
            self.assertNotEqual(patched[-4:], shade[:4])


# The three places in Brave's code, with arbitrary bytes where the pattern allows any.
TAB_CODE = {
    'height': bytes.fromhex('488b75d089f083c02041bfffffff7f70034189c7'),
    'gap': bytes.fromhex('837f1000428d443e040f45c64883c748'),
    'icons': bytes.fromhex('bf2a000000e80a0b0c0d4139c70f8cba000000488b8b000600004885c9'),
}


# The same places as compiled in Brave 1.101.63: other registers, REX prefixes and layout constant.
TAB_CODE_1_101 = {
    'height': bytes.fromhex('4489d083c02041bcffffff7f70034189c4'),
    'gap': bytes.fromhex('41837f1000438d442204410f45c249 83c748'.replace(' ', '')),
    'icons': bytes.fromhex('bf2c000000e8a8d81af84139c70f8cba000000488b8b000600004885c9'),
}


class TabRowTests(unittest.TestCase):
    def build(self, tmp, code):
        layout = Layout(tmp)
        (layout.source / 'brave').write_bytes(fake_brave() + code)
        warnings = []
        patched = brave_groups.ensure(layout.source, layout.where, warnings.append).read_bytes()
        return patched[-len(code):], warnings

    def test_rows_shrink_and_icons_stay(self):
        with tempfile.TemporaryDirectory() as tmp:
            patched, warnings = self.build(tmp, b''.join(TAB_CODE.values()))
        expected = dict(TAB_CODE)
        expected['height'] = expected['height'].replace(b'\x83\xc0\x20', bytes([0x83, 0xC0, brave_tabs.ROW_HEIGHT]))
        expected['gap'] = expected['gap'].replace(b'\x3e\x04', bytes([0x3E, brave_tabs.ROW_GAP]))
        expected['icons'] = expected['icons'].replace(bytes.fromhex('0f8cba000000'), b'\x90' * 6)
        self.assertEqual(patched, b''.join(expected.values()))
        self.assertEqual(warnings, [])

    def test_rows_shrink_in_the_1_101_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            patched, warnings = self.build(tmp, b''.join(TAB_CODE_1_101.values()))
        expected = dict(TAB_CODE_1_101)
        expected['height'] = expected['height'].replace(b'\x83\xc0\x20', bytes([0x83, 0xC0, brave_tabs.ROW_HEIGHT]))
        expected['gap'] = expected['gap'].replace(b'\x22\x04', bytes([0x22, brave_tabs.ROW_GAP]))
        expected['icons'] = expected['icons'].replace(bytes.fromhex('0f8cba000000'), b'\x90' * 6)
        self.assertEqual(patched, b''.join(expected.values()))
        self.assertEqual(warnings, [])

    def test_a_missed_place_is_reported_on_every_start_without_rebuilding(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            (layout.source / 'brave').write_bytes(fake_brave() + TAB_CODE['height'])
            first, second = [], []
            executable = brave_groups.ensure(layout.source, layout.where, first.append)
            inode = executable.stat().st_ino
            brave_groups.ensure(layout.source, layout.where, second.append)
            self.assertEqual(len(first), 1)
            self.assertEqual(first, second)
            self.assertEqual(executable.stat().st_ino, inode)

    def test_a_moved_or_repeated_place_leaves_all_rows_stock(self):
        for code in (TAB_CODE['height'] + TAB_CODE['gap'],
                     b''.join(TAB_CODE.values()) + TAB_CODE['icons']):
            with tempfile.TemporaryDirectory() as tmp:
                patched, warnings = self.build(tmp, code)
            self.assertEqual(patched, code)
            self.assertEqual(len(warnings), 1)
            self.assertIn('icons', warnings[0])


class OverlayTests(unittest.TestCase):
    def test_other_files_are_linked_and_the_executable_is_a_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            layout.ensure()
            overlay = layout.where['overlay']
            self.assertTrue((overlay / 'resources.pak').is_symlink())
            self.assertFalse((overlay / 'brave').is_symlink())
            self.assertEqual((layout.source / 'brave').read_bytes(), fake_brave())

    def test_unchanged_inputs_do_not_rebuild(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            executable = layout.ensure()
            before = executable.stat().st_ino
            layout.ensure()
            self.assertEqual(executable.stat().st_ino, before)

    def test_palette_change_rebuilds(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            first = layout.ensure().read_bytes()
            layout.write_palette(['#2255AA', '#AA5522', '#22AA55', '#AA2255', '#55AA22', '#5522AA'])
            self.assertNotEqual(layout.ensure().read_bytes(), first)

    def test_browser_update_rebuilds_and_relinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            executable = layout.ensure()
            (layout.source / 'brave').write_bytes(fake_brave() + b'new-version')
            (layout.source / 'extra.so').write_bytes(b'x')
            (layout.source / 'resources.pak').unlink()
            layout.ensure()
            self.assertTrue(executable.read_bytes().endswith(b'new-version'.join([b'', b''])) or b'new-version' in executable.read_bytes())
            self.assertTrue((layout.where['overlay'] / 'extra.so').is_symlink())
            self.assertFalse((layout.where['overlay'] / 'resources.pak').is_symlink())

    def test_failed_update_keeps_no_trusted_stamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            layout.ensure()
            (layout.source / 'brave').write_bytes(b'constants moved')
            with self.assertRaises(ValueError):
                layout.ensure()
            stamp = json.loads(layout.where['stamp'].read_text())
            self.assertNotEqual(stamp['source']['size'], len(b'constants moved'))

    def test_prismwing_gets_slots_naming_the_executable(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            executable = layout.ensure()
            published = json.loads(layout.where['slots'].read_text())
            self.assertEqual(published['exe'], str(executable))
            self.assertEqual([slot['name'] for slot in published['slots']], [n for n, _ in brave_groups.SLOTS])
            self.assertTrue(all(slot['color'].startswith('#') and len(slot['color']) == 7 for slot in published['slots']))

    def test_no_palette_means_stock(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            layout.where['palette'].unlink()
            self.assertIsNone(layout.ensure())


class LivePatchTests(unittest.TestCase):
    """Rewrite a child process's mapping of the executable, as the launcher does."""

    CHILD = (
        'import mmap, sys\n'
        'f = open(sys.argv[1], "rb")\n'
        'm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_COPY)\n'
        'print("ready", flush=True)\n'
        'sys.stdin.readline()\n'
        'print(m[:].hex(), flush=True)\n'
    )

    def start(self, path):
        import subprocess as sp
        child = sp.Popen([sys.executable, '-c', self.CHILD, str(path)], stdin=sp.PIPE, stdout=sp.PIPE, text=True)
        self.assertEqual(child.stdout.readline().strip(), 'ready')
        return child

    def test_running_child_sees_new_shades_and_the_file_is_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            executable = layout.ensure()
            current = json.loads(layout.where['stamp'].read_text())['slots']
            on_disk = executable.read_bytes()
            child = self.start(executable)
            try:
                wanted = [{'name': slot['name'], 'color': format(0x101010 * (index + 1) + 0x0A0B0C, '06X')}
                          for index, slot in enumerate(current)]
                counts = brave_groups.live_patch(child.pid, executable.stat().st_ino, current, wanted)
                self.assertEqual(sum(counts.values()), 3 * len(wanted))
                child.stdin.write('\n')
                child.stdin.flush()
                seen = bytes.fromhex(child.stdout.readline().strip())
            finally:
                child.kill()
                child.wait()
            for slot in wanted:
                self.assertEqual(seen.count(bytes.fromhex(slot['color'])[::-1] + b'\xff'), 3)
            for slot in current:
                self.assertEqual(seen.count(bytes.fromhex(slot['color'])[::-1] + b'\xff'), 0)
            self.assertEqual(executable.read_bytes(), on_disk, 'the executable on disk is not modified')

    def test_unexpected_site_counts_write_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            executable = layout.ensure()
            current = json.loads(layout.where['stamp'].read_text())['slots']
            child = self.start(executable)
            try:
                missing = [{'name': current[0]['name'], 'color': 'ABCDEF'}]
                bad_current = [{'name': current[0]['name'], 'color': '123456'}]
                with self.assertRaises(ValueError):
                    brave_groups.live_patch(child.pid, executable.stat().st_ino, bad_current, missing)
                child.stdin.write('\n')
                child.stdin.flush()
                seen = bytes.fromhex(child.stdout.readline().strip())
            finally:
                child.kill()
                child.wait()
            self.assertEqual(seen, executable.read_bytes())

    def test_unchanged_colors_are_a_no_op(self):
        slots = [{'name': 'pink', 'color': 'AABBCC'}]
        self.assertEqual(brave_groups.live_patch(os.getpid(), 0, slots, slots), {})


class LauncherTests(unittest.TestCase):
    def run_launcher(self, tmp, layout, stock_body):
        stock = Path(tmp) / 'stock-brave'
        stock.write_text(stock_body)
        stock.chmod(0o755)
        script = Path(tmp) / 'run.py'
        script.write_text(
            'import sys\n'
            f'sys.path.insert(0, {str(ROOT / "brave")!r})\n'
            'import groups\n'
            f'groups.STOCK = {str(stock)!r}\n'
            'groups.brave_groups.locate_source = lambda *a: groups.brave_groups.Path(' + repr(str(layout.source)) + ')\n'
            'from pathlib import Path\n'
            f'groups.brave_groups.paths = lambda *a: {{k: Path(v) for k, v in {({k: str(v) for k, v in layout.where.items()})!r}.items()}}\n'
            'groups.notify = lambda message: print("notified:", message, flush=True)\n'
            'groups.run(["--flag"])\n')
        return subprocess.run([sys.executable, str(script)], capture_output=True, text=True,
                              env={**os.environ, 'XDG_CONFIG_HOME': str(Path(tmp) / 'nocfg')})

    def test_patch_failure_falls_back_to_the_stock_launcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp, copies=1)
            result = self.run_launcher(tmp, layout, '#!/bin/sh\necho stock "$@"\n')
            self.assertIn('notified: using stock Brave (', result.stdout)
            self.assertIn('stock --flag', result.stdout)

    def test_success_runs_the_patched_executable(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = Layout(tmp)
            # The fake binary is not runnable; success is proven by the exec target.
            result = self.run_launcher(tmp, layout, '#!/bin/sh\necho stock "$@"\n')
            self.assertNotIn('stock --flag', result.stdout)
            self.assertTrue(layout.where['overlay'].joinpath('brave').is_file())


if __name__ == '__main__':
    unittest.main()
