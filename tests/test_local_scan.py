import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'data' / 'scan-local-resources.py'
SPEC = importlib.util.spec_from_file_location('scan_local_resources', SCRIPT)
SCANNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SCANNER)


class LocalScanTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name)
        self.install = self.workspace / 'game'
        self.base = self.install / 'wcfhl' / 'wcfhl_Data' / 'StreamingAssets' / 'bundles'
        self.base.mkdir(parents=True)
        self.out = self.workspace / 'local-resource-inventory.json'

    def run_scan(self, output=None):
        return subprocess.run(
            [sys.executable, '-X', 'utf8', str(SCRIPT), '--launcher-root', str(self.install), '--out', str(output or self.out)],
            capture_output=True, encoding='utf-8', check=False,
        )

    def test_reads_known_layers_and_writes_compatible_snapshot(self):
        roles = self.base / 'character'
        roles.mkdir()
        (roles / '2178_xiean').mkdir()
        (roles / 'README.txt').write_text('ignored', encoding='utf-8')
        icons = self.base / 'gui' / 'sprites' / 'charactericon'
        icons.mkdir(parents=True)
        (icons / 'ignored-directory').mkdir()
        bundle = icons / 'combine.bundle'
        bundle.write_bytes(b'fake bundle')
        (self.base / 'version.txt').write_bytes(b'\xef\xbb\xbf1543011p4\r\n')
        patch = self.base.parent.parent / 'Local' / 'patch'
        (patch / 'character' / '2190_test').mkdir(parents=True)
        (patch / 'version.txt').write_text('1570152p4', encoding='utf-8')

        completed = self.run_scan()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        rows = json.loads(self.out.read_text(encoding='utf-8'))
        self.assertEqual(set(rows), {'base', 'patch'})
        self.assertEqual(rows['base']['version'], '1543011p4')
        self.assertEqual(rows['base']['character_dirs'], ['2178_xiean'])
        self.assertEqual(rows['base']['icon_filenames'], ['combine.bundle'])
        self.assertEqual(rows['patch']['version'], '1570152p4')
        self.assertEqual(rows['patch']['character_dirs'], ['2190_test'])
        self.assertEqual(rows['patch']['icon_filenames'], [])
        self.assertEqual(bundle.read_bytes(), b'fake bundle')

    def test_patch_is_optional(self):
        completed = self.run_scan()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        rows = json.loads(self.out.read_text(encoding='utf-8'))
        self.assertFalse(rows['patch']['present'])
        self.assertEqual(rows['patch']['character_dirs'], [])
        self.assertEqual(rows['patch']['artwork_dirs'], {})
        self.assertEqual(rows['patch']['live2d_character_dirs'], {})

    def test_lists_only_known_artwork_paths_and_live2d_dirs_in_both_layers(self):
        patch_dir = self.base.parent.parent / 'Local' / 'patch'
        names = (
            'characterstandingimage', 'combatcharacterstandingimage', 'charactercardimage',
            'character508', 'characterface', 'fatecharacterimage', 'albumdrawcard', 'albumpainting',
        )
        for root, prefix in [(self.base, ''), (self.base, 'allassetsininitial'),
                             (patch_dir, ''), (patch_dir, 'allassetsininitial')]:
            for name in names:
                directory = root / prefix / 'gui' / 'sprites' / name
                directory.mkdir(parents=True)
                (directory / 'sunquan_b.png.bundle').write_bytes(b'example')
                (directory / 'combine.bundle.manifest').write_bytes(b'example')
                (directory / 'ignored-child').mkdir()
            models = root / prefix / 'live2d' / 'character'
            (models / '2178_xiean_2d' / 'source').mkdir(parents=True)
            (models / '2177_sunquan_2d').mkdir()
            (models / 'ignored.bundle').write_bytes(b'example')
            unwanted = root / prefix / 'gui' / 'sprites' / 'unrelated'
            unwanted.mkdir(parents=True)
            (unwanted / 'ignored.bundle').write_bytes(b'example')

        real_open = Path.open

        def version_only(path, *args, **kwargs):
            self.assertEqual(path.name, 'version.txt', f'扫描时禁止打开资源文件 {path}')
            return real_open(path, *args, **kwargs)

        for root in (self.base, patch_dir):
            (root / 'version.txt').write_text('example-version', encoding='utf-8')
        with patch.object(Path, 'open', version_only), patch('builtins.open', side_effect=AssertionError('扫描时禁止打开资源文件')):
            rows = SCANNER.scan(self.install)
        for key in ('base', 'patch'):
            expected = {
                f'{prefix}gui/sprites/{name}': ['combine.bundle.manifest', 'sunquan_b.png.bundle']
                for prefix in ('', 'allassetsininitial/') for name in names
            }
            self.assertEqual(rows[key]['artwork_dirs'], expected)
            self.assertEqual(rows[key]['live2d_character_dirs'], {
                'live2d/character': ['2177_sunquan_2d', '2178_xiean_2d'],
                'allassetsininitial/live2d/character': ['2177_sunquan_2d', '2178_xiean_2d'],
            })

    def test_preserves_empty_artwork_directory_and_skips_reparse_points(self):
        sprites = self.base / 'gui' / 'sprites'
        (sprites / 'characterstandingimage').mkdir(parents=True)
        artwork = sprites / 'charactercardimage'
        artwork.mkdir()
        (artwork / 'hidden.bundle').write_bytes(b'example')
        initial = self.base / 'allassetsininitial'
        (initial / 'gui' / 'sprites' / 'characterstandingimage').mkdir(parents=True)
        real_lstat = Path.lstat

        def reparse(path):
            if path in (artwork, initial):
                return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
            return real_lstat(path)

        with patch.object(Path, 'lstat', reparse):
            rows = SCANNER.scan(self.install)
        self.assertEqual(rows['base']['artwork_dirs'], {'gui/sprites/characterstandingimage': []})
        self.assertTrue(any('charactercardimage' in warning for warning in rows['base']['warnings']))
        self.assertTrue(any('allassetsininitial' in warning for warning in rows['base']['warnings']))

    def test_existing_output_is_never_overwritten(self):
        self.out.write_bytes(b'old snapshot')
        self.assertEqual(self.run_scan().returncode, 1)
        self.assertEqual(self.out.read_bytes(), b'old snapshot')

    def test_installation_path_is_never_used_for_output(self):
        target = self.base / 'snapshot.json'
        self.assertEqual(self.run_scan(target).returncode, 1)
        self.assertFalse(target.exists())

    def test_links_are_not_scanned_and_cannot_redirect_output_to_installation(self):
        roles = self.workspace / 'other-roles'
        (roles / 'outside').mkdir(parents=True)
        alias = self.workspace / 'base-alias'
        try:
            (self.base / 'character').symlink_to(roles, target_is_directory=True)
            alias.symlink_to(self.base, target_is_directory=True)
        except OSError as error:
            self.skipTest(f'无法创建测试用符号链接 {error}')

        completed = self.run_scan()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        rows = json.loads(self.out.read_text(encoding='utf-8'))
        self.assertEqual(rows['base']['character_dirs'], [])
        self.assertTrue(any('character' in warning for warning in rows['base']['warnings']))
        self.assertEqual(self.run_scan(alias / 'forbidden.json').returncode, 1)
        self.assertFalse((self.base / 'forbidden.json').exists())

    def test_windows_reparse_point_uses_metadata_even_when_target_is_directory(self):
        character = self.base / 'character'
        (character / 'outside').mkdir(parents=True)
        real_lstat = Path.lstat

        def reparse(path):
            if path == character:
                return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
            return real_lstat(path)

        with patch.object(Path, 'lstat', reparse):
            rows = SCANNER.scan(self.install)
        self.assertEqual(rows['base']['character_dirs'], [])
        self.assertIn('重解析点', rows['base']['warnings'][0])

    def test_resolved_output_parent_inside_installation_is_rejected(self):
        alias = self.workspace / 'base-alias'
        alias.mkdir()
        real_resolve = Path.resolve

        def redirected(path, *, strict=False):
            if path == Path(os.path.abspath(alias)):
                return self.base.resolve(strict=True)
            return real_resolve(path, strict=strict)

        with patch.object(Path, 'resolve', redirected), self.assertRaisesRegex(ValueError, '输出路径指向游戏安装目录'):
            SCANNER.validate_output(self.install, self.install.resolve(strict=True), alias / 'forbidden.json')


if __name__ == '__main__':
    unittest.main()
