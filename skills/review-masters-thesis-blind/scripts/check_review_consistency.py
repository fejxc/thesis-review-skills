#!/usr/bin/env python3
"""Check explicit fields in a complete default-rubric Markdown report; no academic judgment."""
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

CRITERIA = ['选题与研究意义','文献综述与问题定位','研究成果与创新性','科研能力与实验/工程验证','论文规范与写作质量']

def check(text):
    errors, warnings = [], []
    scores = {}
    # Ignore fenced examples and restrict to the scoring summary if present.
    text = re.sub(r'(?ms)^\s*```[^\n]*\n.*?^\s*```[^\n]*$', '', text)
    section = re.search(r'(?ms)^##\s+5[.、]\s*评分汇总\s*\n(.*?)(?=^##\s|\Z)', text)
    if not section:
        return ['缺少评分汇总：仅核对完整默认模板，不适用于局部预审或学校自定义标准。'], []
    s = section.group(1).replace('**','').replace('`','')
    def field(name, pattern):
        vals = re.findall(r'(?m)^\s*(?:-\s*)?'+re.escape(name)+r'\s*[:：]\s*([^\n]+)',s)
        if len(vals)!=1 or not re.fullmatch(pattern, vals[0].strip()):
            errors.append(f'字段缺失、重复或未填写：{name}')
            return None
        return vals[0].strip()
    def number(name):
        vals = re.findall(r'(?m)^\s*\|\s*'+re.escape(name)+r'\s*\|\s*([^|\n]+)\|',s)
        if len(vals)!=1:
            errors.append(f'评分行缺失或重复：{name}'); return None
        raw=vals[0].strip().removesuffix('/100').strip()
        try:
            v=Decimal(raw)
            if not v.is_finite() or not 0<=v<=100: raise ValueError()
        except (InvalidOperation,ValueError):
            errors.append(f'无效分数（应为0–100）：{name}'); return None
        return v
    for name in CRITERIA:
        v=number(name)
        if v is not None: scores[name]=v
    total=number('内部参考总分')
    grade=field('学术水平等级',r'[ABCD]')
    rec=field('答辩建议',r'[ABCD](?:[\s：:（(].*)?')
    if rec and ('/' in rec or '／' in rec): errors.append('答辩建议含备选值'); rec=None
    objection=field('异议判定',r'存在重大异议|不存在重大异议')
    p0=field('影响核心成立性的未解决P0',r'是|否')
    if len(scores)==5 and total is not None:
        avg=sum(scores.values())/5
        if abs(avg-total)>Decimal('0.05'): errors.append(f'内部参考总分与五项等权均分不符（均分 {avg}）')
        expected='A' if avg>=90 else 'B' if avg>=80 else 'C' if avg>=60 else 'D'
        if grade and grade!=expected: warnings.append('等级与默认均分区间不同，需人工检查调整理由。')
    trigger=any(v<60 for v in scores.values()) or grade=='D' or (rec and rec[0] in 'CD') or p0=='是'
    if trigger:
        if objection=='不存在重大异议': errors.append('触发硬规则，却写为不存在重大异议。')
        if rec and rec[0]=='A': errors.append('触发硬规则，不得建议直接答辩。')
    elif objection=='存在重大异议': warnings.append('未识别到默认硬规则触发项，请人工核验异议依据。')
    return errors,warnings

def main():
    if len(sys.argv)!=2:
        print('Usage: python3 check_review_consistency.py <report.md>',file=sys.stderr); return 2
    try: text=Path(sys.argv[1]).read_text(encoding='utf-8')
    except (OSError,UnicodeError) as exc: print(f'ERROR: {exc}',file=sys.stderr); return 2
    errors,warnings=check(text)
    for w in warnings: print('WARNING:',w)
    for e in errors: print('ERROR:',e)
    print('FAILED: 请人工复核。' if errors else 'PASS: 未发现已解析字段的硬规则冲突；不代表学术审查通过。')
    return int(bool(errors))
if __name__=='__main__': raise SystemExit(main())
