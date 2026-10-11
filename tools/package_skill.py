#!/usr/bin/env python3
"""Package a committed public tree; never read runtime credentials or working files."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = {'.gitignore', 'LICENSE', 'README.md', 'SKILL.md', 'THIRD_PARTY_NOTICES.md'}
FOLDERS = {'agents', 'assets', 'docs', 'references', 'scripts', 'tools'}


def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args])


def build(version, output):
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version):
        raise ValueError('Version must be x.y.z')
    commit = git('rev-parse', 'HEAD').decode().strip()
    entries = []
    for record in git('ls-tree', '-rz', 'HEAD').split(b'\0'):
        if not record:
            continue
        meta, raw_name = record.split(b'\t', 1)
        mode, kind, oid = meta.split()
        name = raw_name.decode('utf-8')
        path = Path(name)
        if name not in ROOT_FILES and path.parts[0] not in FOLDERS:
            raise ValueError('Unreviewed package path: ' + name)
        if mode not in (b'100644', b'100755') or kind != b'blob':
            raise ValueError('Only regular tracked files may be packaged: ' + name)
        if any(part in ('.git', '.venv', '__pycache__', 'node_modules', 'credentials.json', '.env') for part in path.parts):
            raise ValueError('Private/runtime path in public tree: ' + name)
        entries.append((name, int(mode, 8), git('cat-file', 'blob', oid.decode())))
    manifest = {'version': version, 'repository': 'https://github.com/touensan/coolapk-skill', 'commit': commit, 'license': 'MIT'}
    entries.append(('RELEASE.json', 0o100644, (json.dumps(manifest, indent=2) + '\n').encode()))
    output.mkdir(parents=True, exist_ok=True)
    archive_path = output / ('coolapk-skill-v' + version + '.zip')
    if archive_path.exists():
        raise FileExistsError('Refusing to overwrite release archive: ' + str(archive_path))
    with ZipFile(archive_path, 'x', ZIP_DEFLATED) as archive:
        for name, mode, content in sorted(entries):
            info = ZipInfo('coolapk/' + name, (2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = mode << 16
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, content)
    digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    archive_path.with_suffix('.zip.sha256').write_text(digest + '  ' + archive_path.name + '\n', encoding='ascii')
    print(json.dumps({**manifest, 'archive': str(archive_path), 'sha256': digest, 'files': len(entries)}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    build(args.version, args.output)
