#!/usr/bin/env python3
"""Check explicit scoring fields in a complete Markdown review report; no academic judgment.

Profiles (chosen with --profile, otherwise detected from section 5):
  internal           five-criterion internal rubric, equal weights (review-rubric.md)
  zstu-academic      浙江理工大学学术型硕士评阅意见书, weights 0.2/0.3/0.2/0.3 (zstu-review-profile.md)
  zstu-professional  浙江理工大学工程硕士评阅意见书, weights 0.1/0.45/0.3/0.15, row names by thesis type
"""
import argparse
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

CRITERIA = ['选题与研究意义', '文献综述与问题定位', '研究成果与创新性', '科研能力与实验/工程验证', '论文规范与写作质量']
# Report row name, letter in the school form, weight shown in the report, weight used for arithmetic.
ZSTU_ROWS = [
    ('选题与综述', 'A', '20%', '0.2'),
    ('研究方案、实验设计、数据处理与结论', 'B', '30%', '0.3'),
    ('论文的严谨性和写作水平', 'C', '20%', '0.2'),
    ('学术成果', 'D', '30%', '0.3'),
]
_ZSTU_PRO_A = ('选题与综述', 'A', '10%', '0.1')
_ZSTU_PRO_D = ('写作规范', 'D', '15%', '0.15')
# Professional (工程硕士) review form: A and D are shared, B and C depend on the thesis type.
ZSTU_PRO_ROWS = {
    kind: [_ZSTU_PRO_A, (b, 'B', '45%', '0.45'), (c, 'C', '30%', '0.3'), _ZSTU_PRO_D]
    for kind, b, c in [
        ('产品研发', '研发内容与方法', '产品实用性与创新性'),
        ('应用研究', '研究内容与方法', '研究成果'),
        ('工程／项目管理', '研究内容与方法', '研究成果'),
        ('工程设计', '设计内容与方法', '设计成果'),
        ('调研报告', '调研内容与方法', '调研成果'),
    ]
}
ZSTU_TYPES = list(ZSTU_PRO_ROWS)
# Minimum total, risk band shown in the report, 盲审结论判断 derived for one review copy.
ZSTU_BANDS = [
    (Decimal(85), '85分及以上', '达到同意答辩线'),
    (Decimal(75), '75至不足85分', '达到同意答辩线'),
    (Decimal(70), '70至不足75分', '低于同意答辩线'),
    (Decimal(60), '60至不足70分', '触发加审'),
    (None, '不足60分', '不满足通过条件'),
]
ZSTU_PASS_LINE = Decimal(75)
_NOTE = r'(?:\s*[（(][^()（）\n]*[)）])?'
_P0_ITEM = r'(?:^|[\s\[【(])P0(?:[\s\]】)：:.\-]|$)'
_P0_NEG = r'(?:^|[\s(（\[【])(?:无|暂无|没有)\s*P0|P0(?:\s*问题)?\s*[（(]\s*(?:无|暂无|已解决)\s*[)）]'

PROFILES = {
    'internal': {
        'section': '评分汇总',
        'detect': ['选题与研究意义'],
        'total': '内部参考总分',
        'rows': [(name, '', None, '0.2') for name in CRITERIA],
        'missing': '缺少评分汇总：仅核对完整默认模板，不适用于局部预审或学校自定义标准。',
    },
    # Listed before zstu-academic: a professional report names criterion A "选题与综述" as well.
    'zstu-professional': {
        'section': '评分汇总',
        'total': '总分',
        'rows': None,
        'detect': ['论文类型', '研发内容与方法', '研究内容与方法', '设计内容与方法', '调研内容与方法'],
        'missing': '缺少评分汇总：仅核对采用 zstu-review-profile.md 的完整专业型报告。',
    },
    'zstu-academic': {
        'section': '评分汇总',
        'detect': ['选题与综述'],
        'total': '总分',
        'rows': ZSTU_ROWS,
        'missing': '缺少评分汇总：仅核对采用 zstu-review-profile.md 的完整学术型报告。',
    },
}


def strip_fenced(text):
    """Drop fenced code blocks so examples are not parsed as report fields."""
    return re.sub(r'(?ms)^\s*```[^\n]*\n.*?^\s*```[^\n]*$', '', text)


def section(text, num, title):
    """Return the body of Markdown level-2 section `<num>. <title>`, or None."""
    m = re.search(rf'(?ms)^##\s+{num}[.、]\s*{title}\s*\n(.*?)(?=^##\s|\Z)', text)
    return m.group(1) if m else None


def section5(text, title):
    return section(text, 5, re.escape(title))


def detect_profile(text):
    """Return the first profile key whose markers appear in the report's section 5, or None."""
    clean = strip_fenced(text)
    for key, p in PROFILES.items():
        s = section5(clean, p['section'])
        if s and any(marker in s for marker in p['detect']):
            return key
    return None


def zstu_band(total):
    """Map one review copy's total to (risk band, 盲审结论判断)."""
    for minimum, band, decision in ZSTU_BANDS:
        if minimum is None or total >= minimum:
            return band, decision


def internal_grade(avg):
    return 'A' if avg >= 90 else 'B' if avg >= 80 else 'C' if avg >= 60 else 'D'


def parse_score(raw, label):
    cleaned = re.sub(r'\s*(?:/\s*100|分)\s*$', '', raw.strip())
    try:
        v = Decimal(cleaned)
        if not v.is_finite() or not 0 <= v <= 100:
            raise ValueError()
    except (InvalidOperation, ValueError):
        return None, f'无效分数（应为0–100）：{label}'
    return v, None


def normalize_pro_kind(raw):
    compact = re.sub(r'\s*([／/])\s*', '／', raw.strip())
    return compact


class Section:
    def __init__(self, body):
        self.body = body.replace('**', '').replace('`', '')

    def field(self, name, pattern, label):
        """Return (value, error). name is a regex for the field name; the value must fullmatch pattern."""
        vals = re.findall(r'(?m)^\s*(?:-\s*)?' + name + r'\s*[:：]\s*([^\n]+)', self.body)
        if len(vals) != 1 or not re.fullmatch(pattern, vals[0].strip()):
            return None, f'字段缺失、重复或未填写：{label}'
        return vals[0].strip(), None

    def choice(self, name, core_pattern, label, *, collapse_ws=False):
        """Match a field whose canonical value may carry a trailing parenthetical note."""
        vals = re.findall(r'(?m)^\s*(?:-\s*)?' + name + r'\s*[:：]\s*([^\n]+)', self.body)
        if len(vals) != 1:
            return None, f'字段缺失、重复或未填写：{label}'
        m = re.fullmatch(r'([^（()\n]+?)' + _NOTE, vals[0].strip())
        if not m:
            return None, f'字段缺失、重复或未填写：{label}'
        core = re.sub(r'\s+', '', m.group(1)) if collapse_ws else m.group(1).strip()
        if not re.fullmatch(core_pattern, core):
            return None, f'字段缺失、重复或未填写：{label}'
        return core, None

    def number(self, name, label):
        """Return (Decimal score, error) from the second cell of a table row."""
        vals = re.findall(r'(?m)^\s*\|\s*' + name + r'\s*\|\s*([^|\n]+)\|', self.body)
        if len(vals) != 1:
            return None, f'评分行缺失或重复：{label}'
        return parse_score(vals[0], label)


def take(errors, result):
    value, err = result
    if err:
        errors.append(err)
    return value


def _tier_range_ok(tier_text, score):
    compact = re.sub(r'\s+', '', tier_text)
    if compact.startswith(('90分以上', '90分及以上')):
        return score >= 90, '90分以上'
    if re.match(r'^75[～~—\-]89(?:分|$)', compact):
        return 75 <= score < 90, '75～89分'
    if re.match(r'^60[～~—\-]74(?:分|$)', compact):
        return 60 <= score < 75, '60～74分'
    if compact.startswith(('59分以下', '不足60分')):
        return score < 60, '59分以下'
    return True, None


def check_section4(clean, rows, scores, errors, *, check_tier=False):
    """Cross-check section 4 subsection headings, item scores and ZSTU tier labels against section 5."""
    s4 = section(clean, 4, r'(?:五项)?分项评价')
    if s4 is None or len(scores) != len(rows):
        return
    clean4 = s4.replace('**', '').replace('`', '')
    blocks = re.findall(r'(?ms)^###\s+4\.(\d+)\s+([^\n]+)\n(.*?)(?=^###\s+4\.|\Z)', clean4)
    if not blocks:
        return
    if len(blocks) != len(rows):
        errors.append(f'第 4 节分项数量（{len(blocks)}）与第 5 节评分项目数（{len(rows)}）不符。')
        return
    for idx, (sub_num, heading, body) in enumerate(blocks):
        name, letter, *_ = rows[idx]
        if sub_num != str(idx + 1):
            errors.append(f'第 4 节子标题编号不连续：### 4.{sub_num} {heading}')
        if name not in heading:
            errors.append(f'第 4.{sub_num} 节标题与第 5 节项目名称不匹配（应包含“{name}”）。')
        score_vals = re.findall(r'(?m)^\s*(?:-\s*)?(?:分数|得分)\s*[:：]\s*([^\n]+)', body)
        if len(score_vals) == 1:
            v4, err = parse_score(score_vals[0], f'第 4.{sub_num} 节 {name}')
            if err:
                errors.append(err)
            elif v4 != scores[idx]:
                errors.append(f'第 4.{sub_num} 节（{name}）得分 {v4} 与第 5 节汇总表得分 {scores[idx]} 不一致。')
            if check_tier and v4 is not None:
                tier_vals = re.findall(r'(?m)^\s*(?:-\s*)?对应档位描述\s*[:：]\s*([^\n]+)', body)
                if len(tier_vals) == 1:
                    ok, tier_label = _tier_range_ok(tier_vals[0], v4)
                    if not ok:
                        errors.append(f'第 4.{sub_num} 节（{name}）得分 {v4} 与对应档位“{tier_label}”不符。')
        elif len(score_vals) > 1:
            errors.append(f'第 4.{sub_num} 节（{name}）存在多个得分字段。')


def check_section6(clean, p0, errors, warnings):
    """Cross-check section 6 P0 issue items against section 5's unresolved-P0 declaration."""
    s6 = section(clean, 6, r'主要问题与修改建议')
    if s6 is None or p0 is None:
        return
    clean6 = s6.replace('**', '').replace('`', '')
    headings = [h.strip() for h in re.findall(r'(?m)^#{3,4}\s+([^\n]+)', clean6)]
    bullets = [b.strip() for b in re.findall(r'(?m)^\s*[-*]\s+((?:\[P0\]|【P0】|P0\s*[:：\-])[^\n]*)', clean6)]
    issue_headings = [h for h in headings if '[编号]' not in h and '[级别]' not in h]
    p0_items = [
        item for item in (*issue_headings, *bullets)
        if re.search(_P0_ITEM, item) and not re.search(_P0_NEG, item)
    ]
    if p0 == '否' and p0_items:
        errors.append('第 6 节列出了 P0 问题条目，但第 5 节“影响核心成立性的未解决P0”填写为“否”。')
    elif p0 == '是' and not p0_items:
        if issue_headings:
            errors.append('第 5 节“影响核心成立性的未解决P0”为“是”，但第 6 节问题条目中未见 P0 级别标题。')
        else:
            warnings.append('第 5 节“影响核心成立性的未解决P0”为“是”，请确认第 6 节已明确列出对应 P0 问题。')


def check_internal(s, clean=''):
    errors, warnings = [], []
    scores = []
    for name, letter, _, weight in PROFILES['internal']['rows']:
        v = take(errors, s.number(re.escape(name), name))
        if v is not None:
            scores.append(v)
    total = take(errors, s.number('内部参考总分', '内部参考总分'))
    grade = take(errors, s.choice('学术水平等级', r'([ABCD])(?:\s*级)?', '学术水平等级'))
    if grade:
        grade = grade[0]
    rec = take(errors, s.field('答辩建议', r'[ABCD](?:[\s：:（(].*)?', '答辩建议'))
    if rec and ('/' in rec or '／' in rec):
        errors.append('答辩建议含备选值')
        rec = None
    objection = take(errors, s.choice('异议判定', r'存在重大异议|不存在重大异议', '异议判定'))
    p0 = take(errors, s.choice('影响核心成立性的未解决P0', r'是|否', '影响核心成立性的未解决P0'))
    if len(scores) == 5 and total is not None:
        avg = sum(scores) / 5
        if abs(avg - total) > Decimal('0.05'):
            errors.append(f'内部参考总分与五项等权均分不符（均分 {avg}）')
        elif internal_grade(avg) != internal_grade(total):
            errors.append(f'内部参考总分（{total}）与精确均分（{avg:f}）跨越等级边界，请保留足够小数位后复核等级。')
        expected = internal_grade(avg)
        if grade and grade != expected:
            warnings.append('等级与默认均分区间不同，需人工检查调整理由。')
    trigger = any(v < 60 for v in scores) or grade == 'D' or (rec and rec[0] in 'CD') or p0 == '是'
    if trigger:
        if objection == '不存在重大异议':
            errors.append('触发硬规则，却写为不存在重大异议。')
        if rec and rec[0] == 'A':
            errors.append('触发硬规则，不得建议直接答辩。')
        if p0 == '是' and rec and rec[0] == 'B':
            warnings.append('存在未解决P0但答辩建议为 B（修改后建议答辩），请核对是否应调整为 C（重大修改后重新评审/复审）。')
    elif objection == '存在重大异议':
        warnings.append('未识别到默认硬规则触发项，请人工核验异议依据。')
    check_section4(clean, PROFILES['internal']['rows'], scores, errors)
    check_section6(clean, p0, errors, warnings)
    return errors, warnings


def check_zstu(s, rows, clean=''):
    """Check a Zhejiang Sci-Tech University report. rows is the criterion list, or None when it
    depends on the declared thesis type (professional form)."""
    errors, warnings = [], []
    take(errors, s.field('采用的评阅[表书]', r'[^\n]+', '采用的评阅表/评阅书'))
    if rows is None:
        kind_raw = take(
            errors,
            s.choice('论文类型', r'产品研发|应用研究|工程\s*[／/]\s*项目管理|工程设计|调研报告', '论文类型'),
        )
        kind = normalize_pro_kind(kind_raw) if kind_raw else None
        rows = ZSTU_PRO_ROWS.get(kind, [])
        if not rows:
            errors.append('无法确定论文类型，未核对分项评分行。')
    take(errors, s.field('评阅配置版本', r'[^\n]+', '评阅配置版本'))
    scores = []
    for name, letter, _, weight in rows:
        row = re.escape(name) + r'(?:\s*[（(]\s*' + letter + r'\s*[）)])?'
        v = take(errors, s.number(row, f'{name}（{letter}）'))
        if v is not None:
            scores.append((Decimal(weight), v))
    total = take(errors, s.number('总分', '总分'))
    bands = [b for _, b, _ in ZSTU_BANDS]
    decisions = list(dict.fromkeys(d for _, _, d in ZSTU_BANDS))
    band = take(errors, s.choice('单份风险区间', '|'.join(map(re.escape, bands)), '单份风险区间', collapse_ws=True))
    line = take(errors, s.choice(r'是否达到同意答辩线(?:\s*[（(][^）)\n]*[）)])?', r'是|否', '是否达到同意答辩线'))
    p0 = take(errors, s.choice('影响核心成立性的未解决P0', r'是|否', '影响核心成立性的未解决P0'))
    concl = take(errors, s.choice('盲审结论判断', '|'.join(map(re.escape, decisions)), '盲审结论判断', collapse_ws=True))
    if len(scores) == 4 and total is not None:
        weighted = sum(w * v for w, v in scores)
        formula = '+'.join(weight + letter for _, letter, _, weight in rows)
        if abs(weighted - total) > Decimal('0.05'):
            errors.append(f'总分与加权计算结果不符（{formula} 应为 {weighted:f}）')
        elif zstu_band(weighted) != zstu_band(total) or (weighted >= ZSTU_PASS_LINE) != (total >= ZSTU_PASS_LINE):
            errors.append(f'总分（{total}）与加权精确值（{weighted:f}）跨越评分线边界，请保留足够小数位后复核区间与结论。')
        want_band, want_concl = zstu_band(weighted)
        if band and band != want_band:
            errors.append(f'单份风险区间与总分不符（应为 {want_band}）')
        want_line = '是' if weighted >= ZSTU_PASS_LINE else '否'
        if line and line != want_line:
            errors.append(f'是否达到同意答辩线与总分不符（应为 {want_line}）')
        if concl and concl != want_concl:
            errors.append(f'盲审结论判断与总分不符（应为 {want_concl}）')
        if p0 == '是' and weighted >= ZSTU_PASS_LINE:
            errors.append('存在未解决P0，总分不得达到同意答辩线；请复核B、C或B、D项评分或P0判定。')
        if weighted >= ZSTU_PASS_LINE and any(v < 60 for _, v in scores):
            warnings.append('有分项低于60分但总分达到同意答辩线，请人工核验是否属于核心硬伤。')
    check_section4(clean, rows, [v for _, v in scores], errors, check_tier=True)
    check_section6(clean, p0, errors, warnings)
    return errors, warnings


CHECKERS = {
    'internal': check_internal,
    'zstu-academic': lambda s, clean='': check_zstu(s, ZSTU_ROWS, clean),
    'zstu-professional': lambda s, clean='': check_zstu(s, None, clean),
}


def check(text, profile=None):
    """Return (errors, warnings). profile is None/'auto' for detection or a key of PROFILES."""
    if profile not in (None, 'auto', *PROFILES):
        raise ValueError(f'unknown profile: {profile}')
    clean = strip_fenced(text)
    key = profile if profile in PROFILES else detect_profile(text)
    if key is None:
        if section5(clean, '评分汇总') is not None:
            return ['未识别到内置评分口径（支持 internal、zstu-academic、zstu-professional）；若为其他学校评阅表请人工核对，或用 --profile 指定。'], []
        key = 'internal'
    s = section5(clean, PROFILES[key]['section'])
    if s is None:
        return [PROFILES[key]['missing']], []
    return CHECKERS[key](Section(s), clean)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Check scoring fields of a complete Markdown review report.')
    ap.add_argument('report', help='path to the Markdown report')
    ap.add_argument('--profile', choices=['auto', *PROFILES], default='auto', help="scoring standard; 'auto' detects it from section 5")
    a = ap.parse_args(argv)
    try:
        text = Path(a.report).read_text(encoding='utf-8')
    except (OSError, UnicodeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2
    errors, warnings = check(text, None if a.profile == 'auto' else a.profile)
    for w in warnings:
        print('WARNING:', w)
    for e in errors:
        print('ERROR:', e)
    print('FAILED: 请人工复核。' if errors else 'PASS: 未发现已解析字段的硬规则冲突；不代表学术审查通过。')
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
