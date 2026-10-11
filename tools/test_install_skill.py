#!/usr/bin/env python3
"""Exercise installer behavior with local fixture downloads, never user credentials."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

INSTALLER = Path(__file__).resolve().with_name('install_skill.sh')


class InstallerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='coolapk-installer-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.target = self.root / 'custom path' / 'coolapk'
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        curl = self.bin / 'curl'
        curl.write_text('#!' + sys.executable + '\n' + """
import os, shutil, sys
from pathlib import Path
root = Path(os.environ['COOLAPK_TEST_FIXTURE'])
(root / 'download-called').touch()
url = sys.argv[sys.argv.index('-o') - 1]
source = root / ('package.sha256' if url.endswith('.sha256') else 'package.zip')
shutil.copyfile(source, sys.argv[sys.argv.index('-o') + 1])
""")
        curl.chmod(0o755)
        self.env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ['PATH'], COOLAPK_TEST_FIXTURE=str(self.root))

    def package(self, extra=None):
        records = [
            ('coolapk/SKILL.md', b'---\nname: coolapk\ndescription: fixture\n---\n', 0o100644),
            ('coolapk/scripts/setup.sh', b'#!/bin/sh\nexit 99\n', 0o100755),
            ('coolapk/scripts/coolapk', b'#!/bin/sh\nexit 0\n', 0o100755),
            ('coolapk/RELEASE.json', json.dumps({'version':'1.0.0','repository':'https://github.com/touensan/coolapk-skill'}).encode(), 0o100644),
        ]
        if extra:
            records.append(extra)
        with zipfile.ZipFile(self.root / 'package.zip', 'w') as archive:
            for name, data, mode in records:
                info = zipfile.ZipInfo(name)
                info.create_system = 3
                info.external_attr = mode << 16
                archive.writestr(info, data)
        digest = hashlib.sha256((self.root / 'package.zip').read_bytes()).hexdigest()
        (self.root / 'package.sha256').write_text(digest + '  coolapk-skill-v1.0.0.zip\n')

    def run_installer(self):
        return subprocess.run(['bash', str(INSTALLER), '--dir', str(self.target), '--skip-setup'], env=self.env, capture_output=True, text=True)

    def test_install_with_spaces_preserves_executable_and_skips_setup(self):
        self.package()
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.target / 'SKILL.md').is_file())
        self.assertTrue(os.access(self.target / 'scripts/coolapk', os.X_OK))

    def test_existing_directory_is_untouched_without_download(self):
        self.target.mkdir(parents=True)
        marker = self.target / 'mine.txt'
        marker.write_text('keep')
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(marker.read_text(), 'keep')
        self.assertFalse((self.root / 'download-called').exists())

    def test_bad_digest_creates_no_target(self):
        self.package()
        (self.root / 'package.zip').write_bytes(b'corrupted')
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('SHA-256', result.stderr)
        self.assertFalse(self.target.exists())

    def test_traversal_and_symlink_are_refused_even_with_matching_hash(self):
        for extra in [('coolapk/../../outside.txt', b'bad', 0o100644), ('coolapk/link', b'/tmp', 0o120777)]:
            with self.subTest(name=extra[0]):
                self.package(extra)
                result = self.run_installer()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('不安全', result.stderr)
                self.assertFalse(self.target.exists())


if __name__ == '__main__':
    unittest.main()
