import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('checker',ROOT/'skills/review-masters-thesis-blind/scripts/check_review_consistency.py')
checker=importlib.util.module_from_spec(spec); spec.loader.exec_module(checker)

def report(scores=(85,85,85,85,85),total=85,grade='B',rec='B',objection='不存在重大异议',p0='否'):
    return '\n'.join(['## 5. 评分汇总',*[f'| {k} | {v} | 20% | |' for k,v in zip(checker.CRITERIA,scores)],f'| 内部参考总分 | {total} | 100% | |',f'- 学术水平等级：{grade}',f'- 答辩建议：{rec}',f'- 异议判定：{objection}',f'- 影响核心成立性的未解决P0：{p0}'])

class Checker(unittest.TestCase):
    def test_valid(self): self.assertFalse(checker.check(report())[0])
    def test_decimal(self): self.assertFalse(checker.check(report(scores=(85.5,85,85,85,85),total=85.1))[0])
    def test_p0(self): self.assertTrue(checker.check(report(p0='是'))[0])
    def test_p0_disclosed(self): self.assertFalse(checker.check(report(p0='是',rec='C',objection='存在重大异议'))[0])
    def test_low_score(self): self.assertTrue(checker.check(report(scores=(59,85,85,85,85),total=79.8,grade='C'))[0])
    def test_total(self): self.assertTrue(checker.check(report(total=92))[0])
    def test_partial(self): self.assertTrue(checker.check('局部预审')[0])
    def test_placeholder(self): self.assertTrue(checker.check(report(grade='A / B / C / D'))[0])
    def test_direct_defense(self): self.assertTrue(checker.check(report(p0='是',rec='A',objection='存在重大异议'))[0])
    def test_invalid_score(self): self.assertTrue(checker.check(report(scores=(101,85,85,85,85)))[0])
    def test_duplicate(self): self.assertTrue(checker.check(report()+'\n- 学术水平等级：B')[0])
    def test_template_unfilled(self): self.assertTrue(checker.check((ROOT/'skills/review-masters-thesis-blind/references/report-template.md').read_text())[0])

class Installer(unittest.TestCase):
    def run_install(self,d,*names): return subprocess.run(['bash',str(ROOT/'install.sh'),str(d),*names],capture_output=True,text=True)
    def test_all_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)/'skills path'; self.assertEqual(self.run_install(d).returncode,0); self.assertEqual(len(list(d.iterdir())),5); self.assertNotEqual(self.run_install(d).returncode,0)
    def test_selected(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)/'skills'; self.assertEqual(self.run_install(d,'review-thesis-integrity').returncode,0); self.assertEqual(len(list(d.iterdir())),1)
    def test_invalid(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)/'skills'; self.assertNotEqual(self.run_install(d,'review-thesis-integrity','../bad').returncode,0); self.assertFalse(d.exists())
    def test_duplicate(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)/'skills'; self.assertNotEqual(self.run_install(d,'review-thesis-integrity','review-thesis-integrity').returncode,0); self.assertFalse(d.exists())
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t); (d/'review-thesis-integrity').symlink_to(d/'missing'); self.assertNotEqual(self.run_install(d,'review-thesis-integrity').returncode,0)


# ---- 浙江理工大学评阅配置（zstu-review-profile.md）----

PROFILE=ROOT/'skills/review-masters-thesis-blind/references/zstu-review-profile.md'
SELF_CHECK=ROOT/'skills/review-masters-thesis-blind/references/pre-submission-self-check.md'
def fenced(marker):
    return next(b for b in re.findall(r'(?ms)^\s*```markdown[^\n]*\n(.*?)^\s*```',PROFILE.read_text(encoding='utf-8')) if marker in b)
ACADEMIC='浙江理工大学学术型硕士学位论文评阅意见书（盲审版）'
PROFESSIONAL='浙江理工大学工程硕士学位论文评阅意见书（盲审版）'
def zexpected(rows,scores):
    total=sum(Decimal(w)*v for (_,_,_,w),v in zip(rows,scores))
    return total,*checker.zstu_band(total)
def zreport(scores=(80,80,80,80),rows=checker.ZSTU_ROWS,kind=None,total=None,band=None,line=None,p0='否',concl=None):
    exp=zexpected(rows,scores)
    table=[f'| {n}（{l}） | {v} | {shown} | |' for (n,l,shown,_),v in zip(rows,scores)]
    head=['## 5. 评分汇总',f'- 采用的评阅{"书" if kind else "表"}：{PROFESSIONAL if kind else ACADEMIC}']+([f'- 论文类型：{kind}'] if kind else [])
    return '\n'.join([*head,'- 评阅配置版本：zstu-review-profile.md，核实日期 2026-12-08',*table,f'| 总分 | {total if total is not None else exp[0]} | 100% | |',f'- 单份风险区间：{band or exp[1]}',f'- 是否达到同意答辩线：{line or ("是" if exp[0]>=75 else "否")}',f'- 影响核心成立性的未解决P0：{p0}',f'- 盲审结论判断：{concl or exp[2]}'])
PRO=checker.ZSTU_PRO_ROWS
def preport(scores=(80,80,80,80),kind='应用研究',**kw): return zreport(scores,rows=PRO.get(kind,[]),kind=kind,**kw)

class CheckerZstuAcademic(unittest.TestCase):
    def test_valid_and_detected(self):
        self.assertFalse(checker.check(zreport())[0]); self.assertEqual(checker.detect_profile(zreport()),'zstu-academic')
    def test_weighted_total(self):
        # 90/60/90/60 averages to 75 but weighs 72: an equal-weight total must be rejected.
        self.assertEqual(zexpected(checker.ZSTU_ROWS,(90,60,90,60))[0],Decimal('72.0')); self.assertTrue(checker.check(zreport((90,60,90,60),total=75))[0])
    def test_band(self): self.assertTrue(checker.check(zreport((90,60,90,60),band='75至不足85分'))[0])
    def test_line(self): self.assertTrue(checker.check(zreport((80,60,80,80),line='是'))[0])
    def test_conclusion(self): self.assertTrue(checker.check(zreport((80,40,80,80),concl='达到同意答辩线'))[0])
    def test_p0(self): self.assertTrue(checker.check(zreport(p0='是'))[0])
    def test_low_item_warns_only(self):
        errors,warnings=checker.check(zreport((59,90,90,90))); self.assertFalse(errors); self.assertTrue(warnings)
    def test_boundaries(self):
        band=lambda t:checker.zstu_band(Decimal(t))
        self.assertEqual(band(85),('85分及以上','达到同意答辩线')); self.assertEqual(band(84.9)[0],'75至不足85分')
        self.assertEqual(band(75)[1],'达到同意答辩线'); self.assertEqual(band(74.9),('70至不足75分','低于同意答辩线'))
        self.assertEqual(band(70)[1],'低于同意答辩线'); self.assertEqual(band(69.9),('60至不足70分','触发加审'))
        self.assertEqual(band(60)[1],'触发加审'); self.assertEqual(band(59.9),('不足60分','不满足通过条件'))
    def test_threshold_reports(self):
        for s in (85,75,70,60,59): self.assertFalse(checker.check(zreport((s,s,s,s)))[0],s)
        self.assertTrue(checker.check(zreport((74,74,74,74),line='是'))[0])
    def test_template_unfilled(self): self.assertTrue(checker.check(fenced('## 5. 评分汇总'))[0])
    def test_forced_internal(self): self.assertTrue(checker.check(zreport(),'internal')[0])

class CheckerZstuProfessional(unittest.TestCase):
    def test_valid_and_detected(self):
        # A professional report also names criterion A "选题与综述"; it must not be read as academic.
        self.assertFalse(checker.check(preport())[0]); self.assertEqual(checker.detect_profile(preport()),'zstu-professional')
    def test_weights_differ_from_academic(self):
        # 90/60/60/90 weighs 67.5 on the professional form (触发加审) but 75 on the academic form.
        self.assertEqual(zexpected(PRO['产品研发'],(90,60,60,90))[0],Decimal('67.5'))
        wrong=preport((90,60,60,90),kind='产品研发',total=75,band='75至不足85分',line='是',concl='达到同意答辩线')
        self.assertTrue(checker.check(wrong)[0])
    def test_each_type(self):
        for kind in checker.ZSTU_TYPES: self.assertFalse(checker.check(preport(kind=kind))[0],kind)
    def test_unknown_type(self): self.assertTrue(checker.check(preport(kind='案例分析'))[0])
    def test_rows_must_match_type(self):
        # 应用研究 row names under a declared 调研报告 type: the B and C rows do not match.
        self.assertTrue(checker.check(zreport(rows=PRO['应用研究'],kind='调研报告'))[0])
    def test_p0(self): self.assertTrue(checker.check(preport(p0='是'))[0])
    def test_template_unfilled(self): self.assertTrue(checker.check(fenced('- 论文类型：'))[0])

class CheckerCli(unittest.TestCase):
    def run_cli(self,text,*args):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'report.md'; path.write_text(text,encoding='utf-8')
            return subprocess.run([sys.executable,str(ROOT/'skills/review-masters-thesis-blind/scripts/check_review_consistency.py'),str(path),*args],capture_output=True,text=True)
    def test_profile_flag(self):
        self.assertEqual(self.run_cli(zreport(),'--profile','zstu-academic').returncode,0)
        self.assertEqual(self.run_cli(zreport(),'--profile','internal').returncode,1)
        self.assertEqual(self.run_cli(preport(),'--profile','zstu-professional').returncode,0)
        self.assertEqual(self.run_cli(preport(),'--profile','zstu-academic').returncode,1)
    def test_usage(self):
        self.assertEqual(self.run_cli('局部预审').returncode,1)
        script=ROOT/'skills/review-masters-thesis-blind/scripts/check_review_consistency.py'
        self.assertEqual(subprocess.run([sys.executable,str(script)],capture_output=True).returncode,2)

class SchoolProfile(unittest.TestCase):
    def test_sources_listed(self):
        body,listed=PROFILE.read_text(encoding='utf-8').split('## 来源清单')
        cited={int(n) for n in re.findall(r'来源\s*(\d+)',body)}
        have={int(n) for n in re.findall(r'(?m)^(\d+)\.\s',listed)}
        self.assertTrue(cited); self.assertLessEqual(cited,have); self.assertEqual(have,set(range(1,len(have)+1)))
    def test_heuristics_stay_out_of_school_profile(self):
        # The school profile quotes official documents only; experience-based guidance lives in the self-check.
        for word in ('经验总结','经验参考','小红书','3～5'): self.assertNotIn(word,PROFILE.read_text(encoding='utf-8'))
        self.assertIn('不是任何学校的规定',SELF_CHECK.read_text(encoding='utf-8'))
    def test_bundle_entry_lists_every_skill(self):
        # Clients that install the repository as one skill need a top-level SKILL.md routing to all sub-skills.
        listed=set(re.findall(r'skills/([\w.-]+)/SKILL\.md',(ROOT/'SKILL.md').read_text(encoding='utf-8')))
        self.assertEqual(listed,{p.name for p in (ROOT/'skills').iterdir() if p.is_dir()})
    def test_validate(self):
        self.assertEqual(subprocess.run([sys.executable,str(ROOT/'scripts/validate_skills.py')],capture_output=True).returncode,0)

if __name__=='__main__': unittest.main()
