import importlib.util
import subprocess
import tempfile
import unittest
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
if __name__=='__main__': unittest.main()
