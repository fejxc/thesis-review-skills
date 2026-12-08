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

CRITERIA = ['选题与研究意义','文献综述与问题定位','研究成果与创新性','科研能力与实验/工程验证','论文规范与写作质量']
# Report row name, letter in the school form, weight shown in the report, weight used for arithmetic.
ZSTU_ROWS = [('选题与综述','A','20%','0.2'),
             ('研究方案、实验设计、数据处理与结论','B','30%','0.3'),
             ('论文的严谨性和写作水平','C','20%','0.2'),
             ('学术成果','D','30%','0.3')]
_ZSTU_PRO_A = ('选题与综述','A','10%','0.1')
_ZSTU_PRO_D = ('写作规范','D','15%','0.15')
# Professional (工程硕士) review form: A and D are shared, B and C depend on the thesis type.
ZSTU_PRO_ROWS = {kind: [_ZSTU_PRO_A, (b,'B','45%','0.45'), (c,'C','30%','0.3'), _ZSTU_PRO_D] for kind,b,c in [
    ('产品研发','研发内容与方法','产品实用性与创新性'),
    ('应用研究','研究内容与方法','研究成果'),
    ('工程／项目管理','研究内容与方法','研究成果'),
    ('工程设计','设计内容与方法','设计成果'),
    ('调研报告','调研内容与方法','调研成果')]}
ZSTU_TYPES = list(ZSTU_PRO_ROWS)
# Minimum total, risk band shown in the report, 盲审结论判断 derived for one review copy.
ZSTU_BANDS = [(Decimal(85),'85分及以上','达到同意答辩线'),
              (Decimal(75),'75至不足85分','达到同意答辩线'),
              (Decimal(70),'70至不足75分','低于同意答辩线'),
              (Decimal(60),'60至不足70分','触发加审'),
              (None,'不足60分','不满足通过条件')]
ZSTU_PASS_LINE = Decimal(75)

PROFILES = {
    'internal': {'section':'评分汇总','detect':['选题与研究意义'],'total':'内部参考总分',
                 'rows':[(name,'',None,'0.2') for name in CRITERIA],
                 'missing':'缺少评分汇总：仅核对完整默认模板，不适用于局部预审或学校自定义标准。'},
    # Listed before zstu-academic: a professional report names criterion A "选题与综述" as well.
    'zstu-professional': {'section':'评分汇总','total':'总分','rows':None,
                          'detect':['论文类型','研发内容与方法','研究内容与方法','设计内容与方法','调研内容与方法'],
                          'missing':'缺少评分汇总：仅核对采用 zstu-review-profile.md 的完整专业型报告。'},
    'zstu-academic': {'section':'评分汇总','detect':['选题与综述'],'total':'总分','rows':ZSTU_ROWS,
                      'missing':'缺少评分汇总：仅核对采用 zstu-review-profile.md 的完整学术型报告。'},
}

def strip_fenced(text):
    """Drop fenced code blocks so examples are not parsed as report fields."""
    return re.sub(r'(?ms)^\s*```[^\n]*\n.*?^\s*```[^\n]*$', '', text)

def section5(text, title):
    m = re.search(r'(?ms)^##\s+5[.、]\s*'+re.escape(title)+r'\s*\n(.*?)(?=^##\s|\Z)', text)
    return m.group(1) if m else None

def detect_profile(text):
    """Return the first profile key whose markers appear in the report's section 5, or None."""
    clean = strip_fenced(text)
    for key,p in PROFILES.items():
        s = section5(clean, p['section'])
        if s and any(marker in s for marker in p['detect']): return key
    return None

def zstu_band(total):
    """Map one review copy's total to (risk band, 盲审结论判断)."""
    for minimum,band,decision in ZSTU_BANDS:
        if minimum is None or total>=minimum: return band,decision

class Section:
    def __init__(self, body): self.body = body.replace('**','').replace('`','')
    def field(self, name, pattern, label):
        """Return (value, error). name is a regex for the field name; the value must fullmatch pattern."""
        vals = re.findall(r'(?m)^\s*(?:-\s*)?'+name+r'\s*[:：]\s*([^\n]+)',self.body)
        if len(vals)!=1 or not re.fullmatch(pattern, vals[0].strip()): return None, f'字段缺失、重复或未填写：{label}'
        return vals[0].strip(), None
    def number(self, name, label):
        """Return (Decimal score, error) from the second cell of a table row."""
        vals = re.findall(r'(?m)^\s*\|\s*'+name+r'\s*\|\s*([^|\n]+)\|',self.body)
        if len(vals)!=1: return None, f'评分行缺失或重复：{label}'
        raw=vals[0].strip().removesuffix('/100').strip()
        try:
            v=Decimal(raw)
            if not v.is_finite() or not 0<=v<=100: raise ValueError()
        except (InvalidOperation,ValueError):
            return None, f'无效分数（应为0–100）：{label}'
        return v, None

def take(errors, result):
    value, err = result
    if err: errors.append(err)
    return value

def check_internal(s):
    errors, warnings = [], []
    scores = []
    for name,letter,_,weight in PROFILES['internal']['rows']:
        v = take(errors, s.number(re.escape(name), name))
        if v is not None: scores.append(v)
    total = take(errors, s.number('内部参考总分','内部参考总分'))
    grade = take(errors, s.field('学术水平等级', r'[ABCD]', '学术水平等级'))
    rec = take(errors, s.field('答辩建议', r'[ABCD](?:[\s：:（(].*)?', '答辩建议'))
    if rec and ('/' in rec or '／' in rec): errors.append('答辩建议含备选值'); rec=None
    objection = take(errors, s.field('异议判定', r'存在重大异议|不存在重大异议', '异议判定'))
    p0 = take(errors, s.field('影响核心成立性的未解决P0', r'是|否', '影响核心成立性的未解决P0'))
    if len(scores)==5 and total is not None:
        avg=sum(scores)/5
        if abs(avg-total)>Decimal('0.05'): errors.append(f'内部参考总分与五项等权均分不符（均分 {avg}）')
        expected='A' if avg>=90 else 'B' if avg>=80 else 'C' if avg>=60 else 'D'
        if grade and grade!=expected: warnings.append('等级与默认均分区间不同，需人工检查调整理由。')
    trigger=any(v<60 for v in scores) or grade=='D' or (rec and rec[0] in 'CD') or p0=='是'
    if trigger:
        if objection=='不存在重大异议': errors.append('触发硬规则，却写为不存在重大异议。')
        if rec and rec[0]=='A': errors.append('触发硬规则，不得建议直接答辩。')
    elif objection=='存在重大异议': warnings.append('未识别到默认硬规则触发项，请人工核验异议依据。')
    return errors,warnings

def check_zstu(s, rows):
    """Check a Zhejiang Sci-Tech University report. rows is the criterion list, or None when it
    depends on the declared thesis type (professional form)."""
    errors, warnings = [], []
    take(errors, s.field('采用的评阅[表书]', r'[^\n]+', '采用的评阅表/评阅书'))
    if rows is None:
        kind = take(errors, s.field('论文类型', '|'.join(map(re.escape,ZSTU_TYPES)), '论文类型'))
        rows = ZSTU_PRO_ROWS.get(kind, [])
        if not rows: errors.append('无法确定论文类型，未核对分项评分行。')
    take(errors, s.field('评阅配置版本', r'[^\n]+', '评阅配置版本'))
    scores = []
    for name,letter,_,weight in rows:
        row = re.escape(name)+r'(?:\s*[（(]\s*'+letter+r'\s*[）)])?'
        v = take(errors, s.number(row, f'{name}（{letter}）'))
        if v is not None: scores.append((Decimal(weight),v))
    total = take(errors, s.number('总分','总分'))
    bands = [b for _,b,_ in ZSTU_BANDS]; decisions = list(dict.fromkeys(d for _,_,d in ZSTU_BANDS))
    band = take(errors, s.field('单份风险区间', '|'.join(map(re.escape,bands)), '单份风险区间'))
    line = take(errors, s.field(r'是否达到同意答辩线(?:\s*[（(][^）)\n]*[）)])?', r'是|否', '是否达到同意答辩线'))
    p0 = take(errors, s.field('影响核心成立性的未解决P0', r'是|否', '影响核心成立性的未解决P0'))
    concl = take(errors, s.field('盲审结论判断', '|'.join(map(re.escape,decisions)), '盲审结论判断'))
    if len(scores)==4 and total is not None:
        weighted = sum(w*v for w,v in scores)
        formula = '+'.join(weight+letter for _,letter,_,weight in rows)
        if abs(weighted-total)>Decimal('0.05'): errors.append(f'总分与加权计算结果不符（{formula} 应为 {weighted:f}）')
        want_band, want_concl = zstu_band(weighted)
        if band and band!=want_band: errors.append(f'单份风险区间与总分不符（应为 {want_band}）')
        want_line = '是' if weighted>=ZSTU_PASS_LINE else '否'
        if line and line!=want_line: errors.append(f'是否达到同意答辩线与总分不符（应为 {want_line}）')
        if concl and concl!=want_concl: errors.append(f'盲审结论判断与总分不符（应为 {want_concl}）')
        if p0=='是' and weighted>=ZSTU_PASS_LINE: errors.append('存在未解决P0，总分不得达到同意答辩线；请复核B、C或B、D项评分或P0判定。')
        if weighted>=ZSTU_PASS_LINE and any(v<60 for _,v in scores): warnings.append('有分项低于60分但总分达到同意答辩线，请人工核验是否属于核心硬伤。')
    return errors,warnings

CHECKERS = {'internal':check_internal,
            'zstu-academic':lambda s: check_zstu(s, ZSTU_ROWS),
            'zstu-professional':lambda s: check_zstu(s, None)}

def check(text, profile=None):
    """Return (errors, warnings). profile is None/'auto' for detection or a key of PROFILES."""
    if profile not in (None,'auto',*PROFILES): raise ValueError(f'unknown profile: {profile}')
    key = profile if profile in PROFILES else detect_profile(text)
    key = key or 'internal'
    s = section5(strip_fenced(text), PROFILES[key]['section'])
    if s is None: return [PROFILES[key]['missing']], []
    return CHECKERS[key](Section(s))

def main(argv=None):
    ap = argparse.ArgumentParser(description='Check scoring fields of a complete Markdown review report.')
    ap.add_argument('report', help='path to the Markdown report')
    ap.add_argument('--profile', choices=['auto',*PROFILES], default='auto', help="scoring standard; 'auto' detects it from section 5")
    a = ap.parse_args(argv)
    try: text=Path(a.report).read_text(encoding='utf-8')
    except (OSError,UnicodeError) as exc: print(f'ERROR: {exc}',file=sys.stderr); return 2
    errors,warnings=check(text, None if a.profile=='auto' else a.profile)
    for w in warnings: print('WARNING:',w)
    for e in errors: print('ERROR:',e)
    print('FAILED: 请人工复核。' if errors else 'PASS: 未发现已解析字段的硬规则冲突；不代表学术审查通过。')
    return int(bool(errors))
if __name__=='__main__': raise SystemExit(main())
