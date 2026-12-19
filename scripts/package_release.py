#!/usr/bin/env python3
"""Build clean per-skill release ZIP archives with a single top-level skill folder each."""
import argparse
import hashlib
import zipfile
from pathlib import Path

_SKIP_DIRS = {'__pycache__'}
_SKIP_SUFFIXES = {'.pyc', '.pyo'}


def build_archives(root, out_dir, version=None):
    """Package every skill directory under `root/skills` into `out_dir`.

    Returns a list of dicts: {name, path, size, sha256, entries}.
    """
    root = Path(root).resolve()
    out_dir = Path(out_dir).resolve()
    version = (version or (root / 'VERSION').read_text(encoding='utf-8')).strip()
    if not version:
        raise ValueError('VERSION is empty')
    skills_dir = root / 'skills'
    skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith('.'))
    if not skill_dirs:
        raise ValueError('No skill directories found under skills/')
    out_dir.mkdir(parents=True, exist_ok=True)
    artifacts = []
    for skill in skill_dirs:
        zp = out_dir / f'{skill.name}-v{version}.zip'
        with zipfile.ZipFile(zp, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
            for item in sorted(skill.rglob('*')):
                rel = item.relative_to(skill)
                if any(part.startswith('.') or part in _SKIP_DIRS for part in rel.parts):
                    continue
                if item.suffix in _SKIP_SUFFIXES:
                    continue
                arc = f'{skill.name}/{rel.as_posix()}'
                if item.is_dir():
                    zf.writestr(arc.rstrip('/') + '/', b'')
                elif item.is_file():
                    zf.write(item, arc)
        with zipfile.ZipFile(zp) as zf:
            names = zf.namelist()
            skill_mds = [n for n in names if n.endswith('/SKILL.md')]
            if skill_mds != [f'{skill.name}/SKILL.md']:
                raise ValueError(f'{zp.name}: expected exactly one SKILL.md, got {skill_mds}')
            if any('__pycache__' in n or '.DS_Store' in n or '__MACOSX' in n for n in names):
                raise ValueError(f'{zp.name}: archive contains unwanted metadata')
        digest = hashlib.sha256(zp.read_bytes()).hexdigest()
        artifacts.append({'name': zp.name, 'path': zp, 'size': zp.stat().st_size, 'sha256': digest, 'entries': len(names)})
    return artifacts


def main(argv=None):
    ap = argparse.ArgumentParser(description='Package per-skill release zip archives.')
    ap.add_argument('--out-dir', default='dist', help='output directory for zip archives (default: dist)')
    ap.add_argument('--version', default=None, help='override version string from VERSION')
    ap.add_argument('--verify-tag', default=None, help='fail unless tag matches v<VERSION>')
    a = ap.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    ver = (a.version or (root / 'VERSION').read_text(encoding='utf-8')).strip()
    if a.verify_tag and a.verify_tag != f'v{ver}':
        raise SystemExit(f'ERROR: tag {a.verify_tag} does not match VERSION v{ver}')
    artifacts = build_archives(root, a.out_dir, version=ver)
    for item in artifacts:
        print(f"{item['name']}: {item['entries']} entries, {item['size']} bytes, sha256:{item['sha256']}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
