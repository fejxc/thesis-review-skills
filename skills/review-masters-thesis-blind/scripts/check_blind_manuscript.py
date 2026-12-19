#!/usr/bin/env python3
"""Read-only blind-manuscript inspection, anonymization pre-check, and citation cross-check.

Supports .docx, .tex (file or project directory), .pdf (metadata built-in; full text via
pdftotext/pypdf if installed), and .md/.txt manuscripts. Python 3.9+ stdlib only.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

_PLACEHOLDER_RE = re.compile(r'^(?:[_\-*×xX?？.\s/]+|匿名|隐去|待填|略|无|N/?A|TBD)$', re.IGNORECASE)
_META_LEAK_TAGS = ('creator', 'lastModifiedBy', 'Company', 'Manager', 'Author', 'CreatorTool')
_LEAK_META_KEYS = (
    'author', 'dc:creator', 'docprops/core.xml:creator', 'lastmodified',
    'company', 'manager', 'advisor', 'supervisor', 'teacher', 'studentid',
    'school', 'college', 'university', 'thanks',
    '作者', '导师', '学号', '学院', '学校', '单位',
)
_COVER_KEY_RE = re.compile(
    r'(?m)^[ \t]*(?:作者姓名|研究生姓名|学生姓名|指导教师|导师姓名|合作导师|学\s*号|所在学院|培养单位)\s*[:：]\s*([^\n]{1,80})'
)
_FORBIDDEN_SEC_RE = re.compile(
    r'(?:致\s*谢|后\s*记|攻读(?:硕士|学位)期间(?:发表|取得)的?(?:学术)?(?:论文|成果)|在学期间(?:发表|参与)|个人简历|作者简介|Acknowledg(?:e)?ments?)'
)
_HEADING_PREFIX_RE = re.compile(
    r'^(?:#{1,6}\s+|第[一二三四五六七八九十百0-9]+[章节]\s*|\\(?:chapter|section|subsection)\*?\{)'
)
_SENTENCE_PUNCT_RE = re.compile(r'[。！？；，,;]')
_SELF_ID_PATTERNS = [
    ('自引措辞', re.compile(r'(?:本文作者|笔者|本人|我们)在(?:文献\s*[\[〔【]\d+[\]〕】]|文献|前期|此前)[^\n]{0,20}(?:提出|发表|构建|设计|开展)|(?:笔者|作者|课题组)(?:此前|前期)(?:工作|研究|发表)')),
    ('团队/实验室/单位名称', re.compile(r'(?:本|我)(?:课题组|实验室|团队)|[\u4e00-\u9fa5A-Za-z0-9]{2,16}(?:重点实验室|工程(?:技术)?(?:研究)?中心|课题组)|[\u4e00-\u9fa5A-Za-z0-9]{1,14}(?:大学|学院|研究院|研究所)[\u4e00-\u9fa5A-Za-z0-9]{0,12}(?:实验室|团队|中心|(?:硕士|专业)?学位论文)')),
    ('基金/资助项目编号', re.compile(r'(?:国家自然科学基金|省自然科学基金|国家重点研发计划|省重点研发计划|资助项目|基金项目|项目编号|NSFC|Grant)[^\n。；]{0,24}(?:No\.?\s*)?[A-Za-z0-9][A-Za-z0-9\-]{5,}', re.IGNORECASE)),
    ('邮箱地址', re.compile(r'\b(?!example@|test@|xxx@)[A-Za-z0-9._%+-]+@(?!example\.com|test\.com)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b')),
]
_REPO_URL_RE = re.compile(r'https?://(?:github|gitee)\.com/(?!example|user|xxx|\*\*\*)[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', re.IGNORECASE)
_SELF_REPO_CTX_RE = re.compile(r'(?:本文|本论文|本研究|本项目).{0,10}(?:代码|源码|仓库|地址)|(?:开源|代码)地址|code\s+(?:is\s+)?available', re.IGNORECASE)
_FUND_MENTION_RE = re.compile(r'(?:国家自然科学基金|省自然科学基金|重点研发计划)')
_TEX_META_MACROS = ('author', 'advisor', 'supervisor', 'teacher', 'studentid', 'school', 'college', 'university', 'thanks')
_TEX_META_START_RE = re.compile(r'\\(' + '|'.join(_TEX_META_MACROS) + r')\s*(?:\[[^\]]*\])?\s*\{')
_TOC_LINE_RE = re.compile(r'(?:\.{3,}|…{2,})\s*\d+\s*$')
_HEADING_RE = re.compile(
    r'^(?:#{1,4}\s+.+|第[一二三四五六七八九十百0-9]+[章节]\s*[^\n]*|\d+(?:\.\d+){0,2}\s+[^\n]{2,60}|\\(?:chapter|section|subsection)\*?\{[^}]+\})'
)
_SKIP_TEX_DIRS = {'build', 'out', '_minted', '.git', '__pycache__'}


def _is_masked(val):
    cleaned = re.sub(r'\s+', '', val)
    return not cleaned or bool(_PLACEHOLDER_RE.fullmatch(cleaned))


def _snippet(text, start, end, radius=18):
    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    return text[lo:hi].replace('\n', ' ').strip()


def _strip_tex_comments(text):
    out = []
    for line in text.splitlines():
        m = re.search(r'(?<!\\)%', line)
        out.append(line[:m.start()] if m else line)
    return '\n'.join(out)


def _extract_tex_macros(text):
    """Extract LaTeX metadata macros with balanced nested braces."""
    results = []
    for m in _TEX_META_START_RE.finditer(text):
        depth = 1
        i = m.end()
        while i < len(text) and depth > 0:
            ch = text[i]
            if ch == '\\' and i + 1 < len(text):
                i += 2
                continue
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
            i += 1
        if depth == 0:
            results.append((m.group(1), text[m.end():i - 1].strip()))
    return results


def _decode_pdf_str(raw_bytes, is_hex=False):
    if is_hex:
        cleaned = re.sub(rb'\s+', b'', raw_bytes)
        if len(cleaned) % 2:
            cleaned += b'0'
        try:
            data = bytes.fromhex(cleaned.decode('ascii'))
        except ValueError:
            return ''
        if data.startswith(b'\xfe\xff'):
            return data[2:].decode('utf-16-be', errors='ignore').strip('\x00 ')
        return data.decode('latin-1', errors='ignore').strip('\x00 ')
    # Unescape PDF literal string escapes such as \(, \), \\.
    unescaped = re.sub(rb'\\([()\\])', rb'\1', raw_bytes)
    return unescaped.decode('latin-1', errors='ignore').strip()


def _iter_docx_paragraphs(root):
    """Yield (kind, text) for each <w:p> without duplicating nested textbox/table paragraphs."""
    for p in root.iter():
        if p.tag.split('}')[-1] != 'p':
            continue
        t_parts = []
        del_parts = []
        stack = list(p)
        while stack:
            node = stack.pop(0)
            tag = node.tag.split('}')[-1]
            if tag == 'p':
                continue  # Nested paragraph is visited on its own iteration.
            if tag == 't' and node.text:
                t_parts.append(node.text)
            elif tag == 'delText' and node.text:
                del_parts.append(node.text)
            stack = list(node) + stack
        txt = ''.join(t_parts).strip()
        if txt:
            yield 'text', txt
        dtxt = ''.join(del_parts).strip()
        if dtxt:
            yield 'del', dtxt


def _extract_docx(path):
    metadata = {}
    segments = []
    with zipfile.ZipFile(path) as zf:
        names = set(zf.namelist())
        for prop in ('docProps/core.xml', 'docProps/app.xml'):
            if prop not in names:
                continue
            root = ET.fromstring(zf.read(prop))
            for elem in root.iter():
                tag = elem.tag.split('}')[-1]
                val = (elem.text or '').strip()
                if tag in _META_LEAK_TAGS and val:
                    metadata[f'{prop}:{tag}'] = val
        if 'docProps/custom.xml' in names:
            root = ET.fromstring(zf.read('docProps/custom.xml'))
            for prop_el in root:
                pname = prop_el.attrib.get('name', '').strip()
                val = ''.join(prop_el.itertext()).strip()
                if pname and val:
                    metadata[f'docProps/custom.xml:{pname}'] = val
        xml_targets = [
            n for n in sorted(names)
            if n == 'word/document.xml'
            or re.fullmatch(r'word/(?:header|footer)\d+\.xml', n)
            or n in ('word/comments.xml', 'word/footnotes.xml', 'word/endnotes.xml')
        ]
        for part in xml_targets:
            root = ET.fromstring(zf.read(part))
            paras = []
            dels = []
            for kind, txt in _iter_docx_paragraphs(root):
                (dels if kind == 'del' else paras).append(txt)
            if paras:
                segments.append((part, '\n'.join(paras)))
            if dels:
                segments.append((f'{part}(修订删除)', '\n'.join(dels)))
        # External hyperlink targets may leak personal repos/homepages even when display text is generic.
        for rel in sorted(n for n in names if re.fullmatch(r'word/_rels/.+\.xml\.rels', n)):
            root = ET.fromstring(zf.read(rel))
            urls = []
            for elem in root:
                target = elem.attrib.get('Target', '').strip()
                mode = elem.attrib.get('TargetMode', '')
                if target and (mode == 'External' or target.startswith(('http://', 'https://', 'mailto:'))):
                    urls.append(target)
            if urls:
                segments.append((rel, '\n'.join(urls)))
    return metadata, segments, 'CHECKED'


def _walk_tex_from(entry, root_dir):
    seen = []
    visited = set()

    def walk(fp):
        rp = fp.resolve()
        if rp in visited or not rp.is_file():
            return
        try:
            rp.relative_to(root_dir)
        except ValueError:
            return
        visited.add(rp)
        seen.append(rp)
        raw = _strip_tex_comments(rp.read_text(encoding='utf-8', errors='ignore'))
        for inc in re.findall(r'\\(?:input|include|subfile)\s*\{([^}]+)\}', raw):
            inc = inc.strip()
            cand = (rp.parent / inc) if inc.endswith('.tex') else (rp.parent / f'{inc}.tex')
            if not cand.is_file():
                cand = (root_dir / inc) if inc.endswith('.tex') else (root_dir / f'{inc}.tex')
            walk(cand)

    walk(entry)
    return seen


def _find_referenced_bibs(tex_files, root_dir):
    bibs = []
    seen = set()
    for tf in tex_files:
        raw = _strip_tex_comments(tf.read_text(encoding='utf-8', errors='ignore'))
        for m in re.finditer(r'\\(?:bibliography|addbibresource)\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}', raw):
            for part in m.group(1).split(','):
                name = part.strip()
                if not name:
                    continue
                if not name.endswith('.bib'):
                    name += '.bib'
                for base in (tf.parent, root_dir):
                    cand = (base / name).resolve()
                    try:
                        cand.relative_to(root_dir)
                    except ValueError:
                        continue
                    if cand.is_file() and cand not in seen:
                        seen.add(cand)
                        bibs.append(cand)
    if not bibs:
        bibs = sorted(
            p.resolve() for p in root_dir.rglob('*.bib')
            if not any(part.startswith('.') or part in _SKIP_TEX_DIRS for part in p.relative_to(root_dir).parts)
        )
    return bibs


def _collect_tex_files(entry):
    if entry.is_dir():
        root_dir = entry.resolve()
        all_tex = sorted(
            p for p in root_dir.rglob('*.tex')
            if not any(part.startswith('.') or part in _SKIP_TEX_DIRS for part in p.relative_to(root_dir).parts)
        )
        mains = [
            p for p in all_tex
            if '\\documentclass' in _strip_tex_comments(p.read_text(encoding='utf-8', errors='ignore'))
        ]
        if mains:
            tex_files = []
            seen = set()
            for mp in mains:
                for fp in _walk_tex_from(mp, root_dir):
                    if fp not in seen:
                        seen.add(fp)
                        tex_files.append(fp)
        else:
            tex_files = [p.resolve() for p in all_tex]
        return tex_files, _find_referenced_bibs(tex_files, root_dir)
    root_dir = entry.parent.resolve()
    tex_files = _walk_tex_from(entry, root_dir)
    return tex_files, _find_referenced_bibs(tex_files, root_dir)


def _extract_tex(path):
    tex_files, bib_files = _collect_tex_files(path)
    metadata = {}
    segments = []
    base = path.resolve() if path.is_dir() else path.parent.resolve()
    for tf in tex_files:
        rel = str(tf.relative_to(base)) if tf.is_relative_to(base) else tf.name
        clean = _strip_tex_comments(tf.read_text(encoding='utf-8', errors='ignore'))
        for macro, val in _extract_tex_macros(clean):
            if val and not _is_masked(val):
                metadata[f'{rel}:\\{macro}'] = val
        segments.append((rel, clean))
    for bf in bib_files:
        rel = str(bf.relative_to(base)) if bf.is_relative_to(base) else bf.name
        segments.append((rel, bf.read_text(encoding='utf-8', errors='ignore')))
    return metadata, segments, 'CHECKED'


def _format_page_ranges(pages):
    if not pages:
        return ''
    ranges = []
    start = prev = pages[0]
    for p in pages[1:]:
        if p == prev + 1:
            prev = p
        else:
            ranges.append(f'{start}' if start == prev else f'{start}-{prev}')
            start = prev = p
    ranges.append(f'{start}' if start == prev else f'{start}-{prev}')
    return ', '.join(ranges)


def _extract_pdf(path):
    metadata = {}
    segments = []
    empty_pages = []
    total_pages = None
    raw = path.read_bytes()
    # 1. Inspect uncompressed PDF Info dict (supporting escaped parens) and XMP metadata.
    for key in ('Author', 'Creator', 'Producer', 'Title', 'Subject', 'Keywords'):
        kb = key.encode('ascii')
        for m in re.finditer(rb'/' + kb + rb'\s*\(((?:\\.|[^\\()]){1,300})\)', raw):
            val = _decode_pdf_str(m.group(1))
            if val and not _is_masked(val):
                metadata[f'PDF/{key}'] = val
        for m in re.finditer(rb'/' + kb + rb'\s*<([0-9A-Fa-f\s]{2,600})>', raw):
            val = _decode_pdf_str(m.group(1), is_hex=True)
            if val and not _is_masked(val):
                metadata[f'PDF/{key}'] = val
    for tag in ('dc:creator', 'pdf:Author', 'xmp:CreatorTool', 'dc:title'):
        for m in re.finditer(rf'<{tag}[^>]*>(.*?)</{tag}>', raw.decode('utf-8', errors='ignore'), re.DOTALL):
            val = re.sub(r'<[^>]+>', ' ', m.group(1)).strip()
            if val and not _is_masked(val):
                metadata[f'XMP/{tag}'] = val
    # 2. Enrich metadata and page count via pdfinfo when available.
    if shutil.which('pdfinfo'):
        try:
            res = subprocess.run(['pdfinfo', str(path)], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=15)
            if res.returncode == 0:
                for line in res.stdout.splitlines():
                    if ':' not in line:
                        continue
                    k, v = line.split(':', 1)
                    k, v = k.strip(), v.strip()
                    if k == 'Pages' and v.isdigit():
                        total_pages = int(v)
                    elif k in ('Title', 'Author', 'Creator', 'Producer', 'Subject', 'Keywords') and v:
                        metadata[f'pdfinfo:{k}'] = v
        except (OSError, subprocess.TimeoutExpired):
            pass
    # 3. Extract text via pdftotext or pypdf if available; otherwise mark text NOT_CHECKED.
    text_status = 'NOT_CHECKED'
    if shutil.which('pdftotext'):
        try:
            res = subprocess.run(['pdftotext', '-layout', str(path), '-'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30)
            if res.returncode == 0:
                pages = res.stdout.split('\f')
                if pages and not pages[-1].strip():
                    pages = pages[:-1]
                for idx, page_txt in enumerate(pages, 1):
                    if page_txt.strip():
                        segments.append((f'PDF第{idx}页', page_txt))
                    else:
                        empty_pages.append(idx)
                if segments:
                    text_status = 'CHECKED'
        except (OSError, subprocess.TimeoutExpired):
            pass
    if text_status == 'NOT_CHECKED':
        try:
            import pypdf  # type: ignore
            reader = pypdf.PdfReader(str(path))
            total_pages = total_pages or len(reader.pages)
            empty_pages = []
            if reader.metadata:
                for k, v in reader.metadata.items():
                    if v and str(v).strip():
                        metadata[f'pypdf:{k}'] = str(v).strip()
            for idx, page in enumerate(reader.pages, 1):
                txt = page.extract_text() or ''
                if txt.strip():
                    segments.append((f'PDF第{idx}页', txt))
                else:
                    empty_pages.append(idx)
            if segments:
                text_status = 'CHECKED'
        except Exception:
            pass
    if total_pages and len(segments) + len(empty_pages) < total_pages:
        seen = {int(re.search(r'\d+', loc).group(0)) for loc, _ in segments} | set(empty_pages)
        empty_pages = sorted(set(empty_pages) | (set(range(1, total_pages + 1)) - seen))
    return metadata, segments, text_status, empty_pages


def _is_heading_like(line):
    if _HEADING_PREFIX_RE.match(line):
        return True
    return len(line) <= 28 and not _SENTENCE_PUNCT_RE.search(line)


def _scan_segments(metadata, segments, redact_terms):
    leaks = []
    warnings = []
    # 1. Metadata checks (author/creator/company/advisor etc.; exclude generic PDF Creator/Producer tools unless matched)
    for src, val in sorted(metadata.items()):
        low = src.lower()
        if any(k in low for k in _LEAK_META_KEYS):
            if not _is_masked(val):
                leaks.append({'kind': '元数据/信息字段', 'location': src, 'detail': val})
        elif any(k in low for k in ('creator', 'producer')) and not _is_masked(val):
            warnings.append({'kind': '生成工具元数据（请确认未含单位/个人）', 'location': src, 'detail': val})
        for term in redact_terms:
            if term and term.lower() in val.lower():
                leaks.append({'kind': '指定敏感词(元数据)', 'location': src, 'detail': val})
    # 2. Text body, headers, footers, comments, revisions, hyperlink targets
    for loc, text in segments:
        if loc.endswith('.bib'):
            continue
        is_rels = loc.endswith('.rels')
        for m in _COVER_KEY_RE.finditer(text):
            val = m.group(1).strip()
            if not _is_masked(val):
                leaks.append({'kind': '封面/个人信息栏未隐去', 'location': loc, 'detail': m.group(0).strip()})
        for line_no, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if not stripped:
                continue
            if _FORBIDDEN_SEC_RE.search(stripped):
                if _TOC_LINE_RE.search(stripped):
                    warnings.append({'kind': '目录出现需核对栏目', 'location': f'{loc}:L{line_no}', 'detail': stripped})
                elif _is_heading_like(stripped):
                    leaks.append({'kind': '盲审应隐去章节/栏目', 'location': f'{loc}:L{line_no}', 'detail': stripped})
        for label, pat in _SELF_ID_PATTERNS:
            for m in pat.finditer(text):
                leaks.append({'kind': label, 'location': loc, 'detail': _snippet(text, m.start(), m.end())})
        for m in _REPO_URL_RE.finditer(text):
            ctx = _snippet(text, m.start(), m.end(), radius=24)
            is_self_repo = bool(_SELF_REPO_CTX_RE.search(ctx))
            is_redacted_hit = any(term and term.lower() in m.group(0).lower() for term in redact_terms)
            if is_self_repo or is_redacted_hit:
                leaks.append({'kind': '疑似本文/个人代码仓库链接', 'location': loc, 'detail': ctx})
            else:
                label = '超链接指向外部代码仓库（请确认非作者/课题组仓库）' if is_rels else '外部代码仓库链接（请确认非作者/课题组仓库）'
                warnings.append({'kind': label, 'location': loc, 'detail': ctx})
        for m in _FUND_MENTION_RE.finditer(text):
            ctx = _snippet(text, m.start(), m.end(), radius=20)
            if not any(item['kind'] == '基金/资助项目编号' and m.group(0) in item['detail'] and item['location'] == loc for item in leaks):
                warnings.append({'kind': '提及基金名称（请确认未附项目编号）', 'location': loc, 'detail': ctx})
        for term in redact_terms:
            if not term:
                continue
            for m in re.finditer(re.escape(term), text, re.IGNORECASE):
                leaks.append({'kind': '指定敏感词', 'location': loc, 'detail': _snippet(text, m.start(), m.end())})
    return leaks, warnings


def _expand_num_cites(spec):
    nums = set()
    for part in re.split(r'[,，、;；\s]+', spec.strip()):
        if not part:
            continue
        m = re.fullmatch(r'(\d+)\s*[-–—~～]\s*(\d+)', part)
        if m:
            lo, hi = int(m.group(1)), int(m.group(2))
            if 0 < lo <= hi <= 999 and hi - lo <= 100:
                nums.update(range(lo, hi + 1))
        elif part.isdigit() and 0 < int(part) <= 999:
            nums.add(int(part))
    return nums


def _check_citations(segments):
    bib_texts = [_strip_tex_comments(txt) for loc, txt in segments if loc.endswith('.bib')]
    doc_texts = [txt for loc, txt in segments if not loc.endswith('.bib') and not loc.endswith('.rels') and '(修订删除)' not in loc]
    joined = '\n'.join(doc_texts)
    if bib_texts:
        cited = set()
        nocite_all = False
        for m in re.finditer(r'\\cite[a-zA-Z*]*\s*(?:\[[^\]]*\])*\s*\{([^}]+)\}', joined):
            for k in m.group(1).split(','):
                if k.strip():
                    cited.add(k.strip())
        for m in re.finditer(r'\\nocite\s*\{([^}]+)\}', joined):
            for k in m.group(1).split(','):
                ks = k.strip()
                if ks == '*':
                    nocite_all = True
                elif ks:
                    cited.add(ks)
        all_keys = re.findall(r'(?m)@\w+\s*\{\s*([^,\s]+)\s*,', '\n'.join(bib_texts))
        seen = set()
        dups = sorted({k for k in all_keys if k in seen or seen.add(k)})
        defined = set(all_keys)
        return {
            'mode': 'bibtex',
            'cited_count': len(cited),
            'bib_count': len(defined),
            'missing_in_bib': sorted(cited - defined),
            'uncited_in_bib': [] if nocite_all else sorted(defined - cited),
            'duplicate_bib_keys': dups,
        }
    bib_match = re.search(r'(?ms)^(?:#+\s*|第?\s*)*(?:参考文献|References)\s*$(.*?)(?=^(?:#+\s*)?(?:附录|Appendix|致\s*谢)\b|\Z)', joined)
    if not bib_match:
        return {'mode': 'numeric', 'status': 'NOT_CHECKED', 'reason': '未识别到独立的“参考文献”章节'}
    body = joined[:bib_match.start()]
    bib = bib_match.group(1)
    cited = set()
    for m in re.finditer(r'\[(\d+(?:\s*[-–—~～,，]\s*\d+)*)\]', body):
        cited.update(_expand_num_cites(m.group(1)))
    defined = {int(num) for pair in re.findall(r'(?m)^\s*(?:\[(\d+)\]|(\d+)\.)\s+\S', bib) for num in pair if num}
    return {
        'mode': 'numeric',
        'cited_count': len(cited),
        'bib_count': len(defined),
        'missing_in_bib': sorted(cited - defined),
        'uncited_in_bib': sorted(defined - cited),
    }


def _extract_outline(segments, limit=80):
    outline = []
    for loc, text in segments:
        if loc.endswith('.bib') or loc.endswith('.rels') or '(修订删除)' in loc:
            continue
        for line in text.splitlines():
            s = line.strip()
            if not s or len(s) > 90 or _TOC_LINE_RE.search(s):
                continue
            if _HEADING_RE.match(s):
                outline.append({'location': loc, 'heading': s})
                if len(outline) >= limit:
                    return outline
    return outline


def inspect(path, *, redact_terms=(), check_citations=False, with_outline=False):
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(str(p))
    empty_pages = []
    if p.is_dir():
        metadata, segments, text_status = _extract_tex(p)
        kind = 'tex-dir'
    else:
        ext = p.suffix.lower()
        kind = ext.lstrip('.') or 'text'
        if ext == '.docx':
            metadata, segments, text_status = _extract_docx(p)
        elif ext == '.tex':
            metadata, segments, text_status = _extract_tex(p)
        elif ext == '.pdf':
            metadata, segments, text_status, empty_pages = _extract_pdf(p)
        else:
            metadata, segments, text_status = {}, [(p.name, p.read_text(encoding='utf-8', errors='ignore'))], 'CHECKED'
    leaks, warnings = _scan_segments(metadata, segments, redact_terms)
    result = {
        'target': str(p),
        'format': kind,
        'text_extraction': text_status,
        'metadata_count': len(metadata),
        'leaks': leaks,
        'warnings': warnings,
    }
    if empty_pages:
        result['warnings'].append({
            'kind': 'PDF存在无可提取文本页（疑似图片/扫描页）',
            'location': str(p.name),
            'detail': f'以下页码无可选文本，请人工核查匿名与声明签字：第 {_format_page_ranges(empty_pages)} 页',
        })
    if text_status == 'NOT_CHECKED':
        result['warnings'].append({
            'kind': 'PDF正文未提取',
            'location': str(p.name),
            'detail': '未检测到 pdftotext 或 pypdf，仅检查了未压缩元数据流；正文匿名与引用情况记 NOT_CHECKED。',
        })
    if check_citations:
        result['citations'] = _check_citations(segments) if text_status == 'CHECKED' else {'status': 'NOT_CHECKED'}
    if with_outline:
        result['outline'] = _extract_outline(segments) if text_status == 'CHECKED' else []
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description='Read-only blind-manuscript anonymization & citation pre-check.')
    ap.add_argument('target', help='path to .pdf, .docx, .tex, .md manuscript or TeX directory')
    ap.add_argument('--redact-term', action='append', default=[], help='name/lab/advisor term that must not appear (repeatable)')
    ap.add_argument('--check-citations', action='store_true', help='cross-check in-text citations vs bibliography')
    ap.add_argument('--outline', action='store_true', help='print extracted section headings for thesis mapping')
    ap.add_argument('--json', action='store_true', help='output JSON report')
    a = ap.parse_args(argv)
    try:
        res = inspect(a.target, redact_terms=a.redact_term, check_citations=a.check_citations, with_outline=a.outline)
    except (OSError, zipfile.BadZipFile, ET.ParseError, ValueError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"目标：{res['target']}（格式：{res['format']}，正文读取：{res['text_extraction']}）")
        for item in res['leaks']:
            print(f"LEAK [{item['kind']}] {item['location']}: {item['detail']}")
        for item in res['warnings']:
            print(f"WARNING [{item['kind']}] {item['location']}: {item['detail']}")
        if 'citations' in res:
            cit = res['citations']
            if cit.get('status') == 'NOT_CHECKED':
                print(f"CITATIONS NOT_CHECKED: {cit.get('reason', '正文未读取')}")
            else:
                extra = f"，重复key={cit['duplicate_bib_keys']}" if cit.get('duplicate_bib_keys') else ''
                print(f"CITATIONS ({cit['mode']}): 正文引用 {cit['cited_count']} 项，文献表 {cit['bib_count']} 项；缺失={cit['missing_in_bib']}，未引={cit['uncited_in_bib']}{extra}")
        if 'outline' in res and res['outline']:
            print('OUTLINE:')
            for h in res['outline']:
                print(f"  - [{h['location']}] {h['heading']}")
        if res['leaks']:
            print(f"FAILED: 发现 {len(res['leaks'])} 处疑似匿名或敏感信息问题，请人工核对。")
        elif res['text_extraction'] == 'NOT_CHECKED':
            print('NOT_CHECKED: 仅完成有限元数据检查，未核验正文。')
        else:
            print('PASS: 已扫描范围未发现明显匿名暴露；不替代人工终审。')
    return 1 if res['leaks'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
