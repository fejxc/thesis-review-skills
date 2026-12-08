#!/usr/bin/env python3
"""Lightweight repository check for this bundle's simple frontmatter and local references."""
import re
from pathlib import Path
root=Path(__file__).resolve().parents[1]
errors=[]
folders=sorted((root/'skills').iterdir())
for d in folders:
    f=d/'SKILL.md'
    if not f.is_file(): errors.append(f'{d.name}: missing SKILL.md'); continue
    t=f.read_text(encoding='utf-8')
    m=re.match(r'^---\nname: ([a-z0-9-]+)\ndescription: ([^\n]+)\n---\n',t)
    if not m: errors.append(f'{d.name}: invalid bundle frontmatter'); continue
    name,desc=m.groups()
    if name!=d.name or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',name) or len(name)>64: errors.append(f'{d.name}: invalid name')
    if not 1<=len(desc)<=1024: errors.append(f'{d.name}: invalid description length')
    for ref in set(re.findall(r'(?:references|scripts)/[\w.-]+\.(?:md|py)',t)):
        if not (d/ref).is_file(): errors.append(f'{d.name}: missing {ref}')
    if len(t.splitlines())>500: errors.append(f'{d.name}: skill exceeds 500 lines')
if len(folders)!=5: errors.append('Expected five skill directories')
for e in errors: print('ERROR:',e)
print(f'{len(folders)} skills checked; {len(errors)} error(s).')
raise SystemExit(bool(errors))
