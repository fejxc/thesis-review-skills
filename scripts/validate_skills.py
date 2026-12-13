#!/usr/bin/env python3
"""Repository validation for frontmatter, local references, orphan files and bundle entry."""
import re
from pathlib import Path

_LINK_RE = re.compile(r'\[[^\]]+\]\(([^)\s]+)\)')
_REF_RE = re.compile(r'(?:references|scripts)/[\w.-]+\.(?:md|py)')
_ROOT_REF_RE = re.compile(r'skills/[\w.-]+/(?:SKILL\.md|(?:references|scripts)/[\w.-]+\.(?:md|py))')


def parse_frontmatter(text):
    """Parse minimal YAML frontmatter (single-line scalars and > / | block scalars)."""
    if not text.startswith('---\n'):
        return None
    m = re.search(r'\n---(?:\n|\Z)', text[3:])
    if not m:
        return None
    block = text[4:3 + m.start()]
    data = {}
    lines = block.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith('#'):
            i += 1
            continue
        km = re.match(r'^([A-Za-z0-9_-]+):(.*)$', line)
        if not km:
            return None
        key, rest = km.group(1), km.group(2).strip()
        if key in data:
            return None
        if rest in ('>', '>-', '|', '|-'):
            i += 1
            chunk = []
            while i < len(lines) and (lines[i].startswith((' ', '\t')) or not lines[i].strip()):
                chunk.append(lines[i].strip())
                i += 1
            joiner = '\n' if rest.startswith('|') else ' '
            data[key] = joiner.join(part for part in chunk if part).strip()
            continue
        if rest == '':
            # Nested mapping/list (e.g. metadata:) - consume indented children without failing.
            i += 1
            nested = []
            while i < len(lines) and (lines[i].startswith((' ', '\t')) or not lines[i].strip()):
                nested.append(lines[i])
                i += 1
            data[key] = '\n'.join(nested).strip()
            continue
        if len(rest) >= 2 and rest[0] == rest[-1] and rest[0] in ('"', "'"):
            rest = rest[1:-1]
        data[key] = rest
        i += 1
    return data


def _check_refs_in_file(skill_dir, md_file, errors, label):
    text = md_file.read_text(encoding='utf-8')
    for ref in sorted(set(_REF_RE.findall(text))):
        if not (skill_dir / ref).is_file():
            errors.append(f'{label}: missing {ref}')
    skill_root = skill_dir.resolve()
    for raw_target in _LINK_RE.findall(text):
        target = raw_target.split('#', 1)[0]
        if not target or target.startswith(('http://', 'https://', 'mailto:')):
            continue
        resolved = (md_file.parent / target).resolve()
        try:
            resolved.relative_to(skill_root)
        except ValueError:
            errors.append(f'{label}: link escapes skill directory: {raw_target}')
            continue
        if not resolved.exists():
            errors.append(f'{label}: broken link {raw_target}')


def validate(root):
    """Validate skills under `root` and return (errors, skill_count)."""
    errors = []
    skills_dir = root / 'skills'
    if not skills_dir.is_dir():
        return ['Missing skills/ directory'], 0
    folders = []
    for p in sorted(skills_dir.iterdir()):
        if p.name.startswith('.'):
            continue
        if not p.is_dir():
            errors.append(f'skills/{p.name}: unexpected non-directory entry')
            continue
        folders.append(p)
    for d in folders:
        f = d / 'SKILL.md'
        if not f.is_file():
            errors.append(f'{d.name}: missing SKILL.md')
            continue
        t = f.read_text(encoding='utf-8')
        fm = parse_frontmatter(t)
        if not fm or 'name' not in fm or 'description' not in fm:
            errors.append(f'{d.name}: invalid bundle frontmatter')
            continue
        name, desc = fm['name'], fm['description']
        if name != d.name or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name) or len(name) > 64:
            errors.append(f'{d.name}: invalid name')
        if not 1 <= len(desc) <= 1024:
            errors.append(f'{d.name}: invalid description length')
        if len(t.splitlines()) > 500:
            errors.append(f'{d.name}: skill exceeds 500 lines')
        _check_refs_in_file(d, f, errors, d.name)
        for sub_dir in ('references', 'scripts'):
            sd = d / sub_dir
            if not sd.is_dir():
                continue
            for item in sorted(sd.iterdir()):
                if item.name.startswith('.') or item.name == '__pycache__' or item.suffix in ('.pyc', '.pyo'):
                    continue
                if item.is_file():
                    if item.suffix == '.md':
                        _check_refs_in_file(d, item, errors, f'{d.name}/{sub_dir}/{item.name}')
                    if f'{sub_dir}/{item.name}' not in t and item.name not in t:
                        errors.append(f'{d.name}: unreferenced file {sub_dir}/{item.name}')
    if len(folders) != 5:
        errors.append('Expected five skill directories')
    # Bundle entry: lets clients that require a top-level SKILL.md install the whole repository as one skill.
    entry = root / 'SKILL.md'
    if not entry.is_file():
        errors.append('root: missing SKILL.md (bundle entry)')
    else:
        t = entry.read_text(encoding='utf-8')
        fm = parse_frontmatter(t)
        if not fm or fm.get('name') != 'thesis-review-skills' or not 1 <= len(fm.get('description', '')) <= 1024:
            errors.append('root: invalid bundle entry frontmatter')
        if len(t.splitlines()) > 500:
            errors.append('root: bundle entry exceeds 500 lines')
        if set(re.findall(r'skills/([\w.-]+)/SKILL\.md', t)) != {d.name for d in folders}:
            errors.append('root: bundle entry must list every skill directory')
        for rel in sorted(set(_ROOT_REF_RE.findall(t))):
            if not (root / rel).is_file():
                errors.append(f'root: missing {rel}')
    return errors, len(folders)


def main():
    root = Path(__file__).resolve().parents[1]
    errors, count = validate(root)
    for e in errors:
        print('ERROR:', e)
    print(f'{count} skills checked; {len(errors)} error(s).')
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
