import importlib.util
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from decimal import Decimal
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


checker = load_module('checker', ROOT / 'skills/review-masters-thesis-blind/scripts/check_review_consistency.py')
inspector = load_module('inspector', ROOT / 'skills/review-masters-thesis-blind/scripts/check_blind_manuscript.py')
packager = load_module('packager', ROOT / 'scripts/package_release.py')
validator = load_module('validator', ROOT / 'scripts/validate_skills.py')
TEMPLATE = ROOT / 'skills/review-masters-thesis-blind/references/report-template.md'
PROFILE = ROOT / 'skills/review-masters-thesis-blind/references/zstu-review-profile.md'
ZSTU_ACADEMIC_FORM = ROOT / 'skills/review-masters-thesis-blind/references/zstu-academic-form.md'
ZSTU_PRO_FORM = ROOT / 'skills/review-masters-thesis-blind/references/zstu-professional-form.md'
ZSTU_DOCS = (PROFILE, ZSTU_ACADEMIC_FORM, ZSTU_PRO_FORM)
SELF_CHECK = ROOT / 'skills/review-masters-thesis-blind/references/pre-submission-self-check.md'


def report(scores=(85, 85, 85, 85, 85), total=85, grade='B', rec='B', objection='不存在重大异议', p0='否'):
    return '\n'.join([
        '## 5. 评分汇总',
        *[f'| {k} | {v} | 20% | |' for k, v in zip(checker.CRITERIA, scores)],
        f'| 内部参考总分 | {total} | 100% | |',
        f'- 学术水平等级：{grade}',
        f'- 答辩建议：{rec}',
        f'- 异议判定：{objection}',
        f'- 影响核心成立性的未解决P0：{p0}',
    ])


def full_internal_report(scores=(85, 85, 85, 85, 85), total=85, grade='B', rec='B（修改后建议答辩）', objection='不存在重大异议', p0='否', sec6_heading='### [1] [P2] 补充基线说明'):
    sec4_blocks = [
        f'### 4.{i} {name}\n- 评价：良好。\n- 优点：明确。\n- 不足：略。\n- 证据位置：第 {i} 章\n- 分数：{v}/100\n- 是否低于60分：{"是" if v < 60 else "否"}\n- 达标判断：达标'
        for i, (name, v) in enumerate(zip(checker.CRITERIA, scores), 1)
    ]
    return '\n\n'.join([
        '# 硕士学位论文模拟盲审报告',
        '## 1. 基本信息\n- 论文题目：测试论文',
        '## 2. 总体结论\n- 总体评价：整体达到要求。',
        '## 3. 论文概述与研究地图\n概述。',
        '## 4. 五项分项评价\n\n' + '\n\n'.join(sec4_blocks),
        report(scores=scores, total=total, grade=grade, rec=rec, objection=objection, p0=p0),
        f'## 6. 主要问题与修改建议\n\n按P0、P1、P2、P3排序。\n\n{sec6_heading}\n- 证据位置：第 3 章',
        '## 7. 贡献—证据闭环表\n| 贡献编号 | 论文主张 | 证据来源与协议 | 证据状态 | 允许的结论边界 | 需采取的动作 |\n|---|---|---|---|---|---|',
        '## 8. 论文定位与修改优先级\n说明。',
        '## 9. 最终评审意见\n意见。',
        '## 10. 一致性自检\n- [x] 完成。',
    ])


class Checker(unittest.TestCase):
    def test_valid(self): self.assertFalse(checker.check(report())[0])
    def test_decimal(self): self.assertFalse(checker.check(report(scores=(85.5, 85, 85, 85, 85), total=85.1))[0])
    def test_p0(self): self.assertTrue(checker.check(report(p0='是'))[0])
    def test_p0_disclosed(self): self.assertFalse(checker.check(report(p0='是', rec='C', objection='存在重大异议'))[0])
    def test_p0_rec_b_warns(self):
        errors, warnings = checker.check(report(p0='是', rec='B', objection='存在重大异议'))
        self.assertFalse(errors); self.assertTrue(warnings)
    def test_low_score(self): self.assertTrue(checker.check(report(scores=(59, 85, 85, 85, 85), total=79.8, grade='C'))[0])
    def test_total(self): self.assertTrue(checker.check(report(total=92))[0])
    def test_boundary_rounding(self):
        self.assertTrue(checker.check(report(scores=(80, 80, 80, 80, 79.8), total=80.0))[0])
    def test_partial(self): self.assertTrue(checker.check('局部预审')[0])
    def test_unrecognized_school_profile(self):
        errors, _ = checker.check('## 5. 评分汇总\n| 某校指标 | 88 | 100% | |\n| 总分 | 88 | 100% | |')
        self.assertEqual(len(errors), 1); self.assertIn('未识别到内置评分口径', errors[0])
    def test_placeholder(self):
        self.assertTrue(checker.check(report(grade='A / B / C / D'))[0])
        self.assertTrue(checker.check(report(p0='是 / 否'))[0])
    def test_variants_and_notes(self):
        text = '\n'.join([
            '## 5. 评分汇总',
            f'| {checker.CRITERIA[0]} | 85 / 100 | 20% | |',
            f'| {checker.CRITERIA[1]} | 85分 | 20% | |',
            *[f'| {k} | 85 | 20% | |' for k in checker.CRITERIA[2:]],
            '| 内部参考总分 | 85.0 | 100% | |',
            '- 学术水平等级：B（整体较好）',
            '- 答辩建议：B（修改后建议答辩）',
            '- 异议判定：不存在重大异议（已复核）',
            '- 影响核心成立性的未解决P0：否（无P0）',
        ])
        self.assertEqual(checker.check(text), ([], []))
    def test_direct_defense(self): self.assertTrue(checker.check(report(p0='是', rec='A', objection='存在重大异议'))[0])
    def test_invalid_score(self): self.assertTrue(checker.check(report(scores=(101, 85, 85, 85, 85)))[0])
    def test_duplicate(self): self.assertTrue(checker.check(report() + '\n- 学术水平等级：B')[0])
    def test_template_unfilled(self): self.assertTrue(checker.check(TEMPLATE.read_text(encoding='utf-8'))[0])
    def test_full_internal_report_valid(self):
        self.assertEqual(checker.check(full_internal_report()), ([], []))
    def test_section4_score_mismatch(self):
        bad = full_internal_report().replace('- 分数：85/100', '- 分数：78/100', 1)
        self.assertTrue(checker.check(bad)[0])
    def test_section4_unfilled(self):
        bad = full_internal_report().replace('- 分数：85/100', '- 分数：__/100', 1)
        self.assertTrue(checker.check(bad)[0])
    def test_section6_p0_mismatch(self):
        self.assertTrue(checker.check(full_internal_report(p0='否', sec6_heading='### [1] [P0] 测试集泄漏'))[0])
        self.assertTrue(checker.check(full_internal_report(p0='是', rec='C', objection='存在重大异议', sec6_heading='### [1] [P1] 消融不足'))[0])
        self.assertEqual(checker.check(full_internal_report(p0='是', rec='C', objection='存在重大异议', sec6_heading='### [1] [P0] 无监督学习缺少基线')), ([], []))


class Installer(unittest.TestCase):
    def run_install(self, *args):
        return subprocess.run(['bash', str(ROOT / 'install.sh'), *args], capture_output=True, text=True)

    def test_all_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / 'skills path'
            self.assertEqual(self.run_install(str(d)).returncode, 0)
            self.assertEqual(len(list(d.iterdir())), 5)
            self.assertNotEqual(self.run_install(str(d)).returncode, 0)

    def test_skips_pycache(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / 'skills'
            self.assertEqual(self.run_install(str(d), 'review-masters-thesis-blind').returncode, 0)
            self.assertFalse((d / 'review-masters-thesis-blind/scripts/__pycache__').exists())

    def test_update_flag_and_symlink_safety(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / 'skills'
            self.assertEqual(self.run_install(str(d), 'review-thesis-integrity').returncode, 0)
            target_skill = d / 'review-thesis-integrity/SKILL.md'
            target_skill.write_text('stale', encoding='utf-8')
            self.assertEqual(self.run_install('--update', str(d), 'review-thesis-integrity').returncode, 0)
            self.assertIn('review-thesis-integrity', target_skill.read_text(encoding='utf-8'))
            (d / 'review-thesis-system-audit').symlink_to(d / 'missing')
            self.assertNotEqual(self.run_install('--update', str(d), 'review-thesis-system-audit').returncode, 0)

    def test_selected(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / 'skills'
            self.assertEqual(self.run_install(str(d), 'review-thesis-integrity').returncode, 0)
            self.assertEqual(len(list(d.iterdir())), 1)

    def test_invalid(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / 'skills'
            self.assertNotEqual(self.run_install(str(d), 'review-thesis-integrity', '../bad').returncode, 0)
            self.assertFalse(d.exists())

    def test_duplicate(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / 'skills'
            self.assertNotEqual(self.run_install(str(d), 'review-thesis-integrity', 'review-thesis-integrity').returncode, 0)
            self.assertFalse(d.exists())

    def test_symlink(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / 'review-thesis-integrity').symlink_to(d / 'missing')
            self.assertNotEqual(self.run_install(str(d), 'review-thesis-integrity').returncode, 0)


# ---- 浙江理工大学评阅配置（zstu-review-profile.md）----

def fenced(marker):
    for doc in ZSTU_DOCS:
        for block in re.findall(r'(?ms)^\s*```markdown[^\n]*\n(.*?)^\s*```', doc.read_text(encoding='utf-8')):
            if marker in block:
                return block
    raise StopIteration(marker)


ACADEMIC = '浙江理工大学学术型硕士学位论文评阅意见书（盲审版）'
PROFESSIONAL = '浙江理工大学工程硕士学位论文评阅意见书（盲审版）'


def zexpected(rows, scores):
    total = sum(Decimal(w) * Decimal(str(v)) for (_, _, _, w), v in zip(rows, scores))
    return total, *checker.zstu_band(total)


def zreport(scores=(80, 80, 80, 80), rows=checker.ZSTU_ROWS, kind=None, total=None, band=None, line=None, p0='否', concl=None):
    exp = zexpected(rows, scores)
    table = [f'| {n}（{l}） | {v} | {shown} | |' for (n, l, shown, _), v in zip(rows, scores)]
    head = ['## 5. 评分汇总', f'- 采用的评阅{"书" if kind else "表"}：{PROFESSIONAL if kind else ACADEMIC}'] + ([f'- 论文类型：{kind}'] if kind else [])
    return '\n'.join([
        *head,
        '- 评阅配置版本：zstu-review-profile.md，核实日期 2026-12-08',
        *table,
        f'| 总分 | {total if total is not None else exp[0]} | 100% | |',
        f'- 单份风险区间：{band or exp[1]}',
        f'- 是否达到同意答辩线：{line or ("是" if exp[0] >= 75 else "否")}',
        f'- 影响核心成立性的未解决P0：{p0}',
        f'- 盲审结论判断：{concl or exp[2]}',
    ])


def full_zstu_report(scores=(80, 80, 80, 80), kind=None, tier='75～89 分：较明确', sec4_rows=None):
    rows = checker.ZSTU_PRO_ROWS[checker.normalize_pro_kind(kind)] if kind else checker.ZSTU_ROWS
    s4_rows = sec4_rows or rows
    sec4 = [
        f'### 4.{i} {n}（{l}，权重 {shown}）\n- 评价：良好。\n- 优点：清楚。\n- 不足：无。\n- 证据位置：第 {i} 章\n- 对应档位描述：{tier}\n- 得分：{v}/100'
        for i, ((n, l, shown, _), v) in enumerate(zip(s4_rows, scores), 1)
    ]
    return '\n\n'.join([
        '# 硕士学位论文模拟盲审报告',
        '## 1. 基本信息\n- 论文题目：测试论文',
        '## 2. 总体结论\n- 总体评价：整体较好。',
        '## 3. 论文概述与研究地图\n概述。',
        '## 4. 分项评价\n\n' + '\n\n'.join(sec4),
        zreport(scores=scores, rows=rows, kind=kind),
        '## 6. 主要问题与修改建议\n\n### [1] [P2] 规范小修\n- 证据位置：第 2 章',
    ])


PRO = checker.ZSTU_PRO_ROWS


def preport(scores=(80, 80, 80, 80), kind='应用研究', **kw):
    canon = checker.normalize_pro_kind(kind)
    return zreport(scores, rows=PRO.get(canon, []), kind=kind, **kw)


class CheckerZstuAcademic(unittest.TestCase):
    def test_valid_and_detected(self):
        self.assertFalse(checker.check(zreport())[0]); self.assertEqual(checker.detect_profile(zreport()), 'zstu-academic')
    def test_full_academic_template_valid(self):
        self.assertEqual(checker.check(full_zstu_report()), ([], []))
    def test_section4_tier_mismatch(self):
        self.assertTrue(checker.check(full_zstu_report(scores=(72, 80, 80, 80), tier='75～89 分：较明确'))[0])
    def test_weighted_total(self):
        # 90/60/90/60 averages to 75 but weighs 72: an equal-weight total must be rejected.
        self.assertEqual(zexpected(checker.ZSTU_ROWS, (90, 60, 90, 60))[0], Decimal('72.0'))
        self.assertTrue(checker.check(zreport((90, 60, 90, 60), total=75))[0])
    def test_band(self): self.assertTrue(checker.check(zreport((90, 60, 90, 60), band='75至不足85分'))[0])
    def test_line(self): self.assertTrue(checker.check(zreport((80, 60, 80, 80), line='是'))[0])
    def test_conclusion(self): self.assertTrue(checker.check(zreport((80, 40, 80, 80), concl='达到同意答辩线'))[0])
    def test_p0(self): self.assertTrue(checker.check(zreport(p0='是'))[0])
    def test_low_item_warns_only(self):
        errors, warnings = checker.check(zreport((59, 90, 90, 90))); self.assertFalse(errors); self.assertTrue(warnings)
    def test_boundaries(self):
        band = lambda t: checker.zstu_band(Decimal(t))
        self.assertEqual(band(85), ('85分及以上', '达到同意答辩线')); self.assertEqual(band(84.9)[0], '75至不足85分')
        self.assertEqual(band(75)[1], '达到同意答辩线'); self.assertEqual(band(74.9), ('70至不足75分', '低于同意答辩线'))
        self.assertEqual(band(70)[1], '低于同意答辩线'); self.assertEqual(band(69.9), ('60至不足70分', '触发加审'))
        self.assertEqual(band(60)[1], '触发加审'); self.assertEqual(band(59.9), ('不足60分', '不满足通过条件'))
    def test_boundary_rounding(self):
        self.assertTrue(checker.check(zreport((75, 75, 75, 74.9), total=75.0, band='75至不足85分', line='是', concl='达到同意答辩线'))[0])
    def test_threshold_reports(self):
        for s in (85, 75, 70, 60, 59): self.assertFalse(checker.check(zreport((s, s, s, s)))[0], s)
        self.assertTrue(checker.check(zreport((74, 74, 74, 74), line='是'))[0])
    def test_template_unfilled(self): self.assertTrue(checker.check(fenced('## 5. 评分汇总'))[0])
    def test_forced_internal(self): self.assertTrue(checker.check(zreport(), 'internal')[0])


class CheckerZstuProfessional(unittest.TestCase):
    def test_valid_and_detected(self):
        # A professional report also names criterion A "选题与综述"; it must not be read as academic.
        self.assertFalse(checker.check(preport())[0]); self.assertEqual(checker.detect_profile(preport()), 'zstu-professional')
    def test_full_pro_template_valid(self):
        self.assertEqual(checker.check(full_zstu_report(kind='应用研究')), ([], []))
    def test_halfwidth_slash_and_notes(self):
        rep = preport(kind='工程/项目管理', band='75 至不足 85 分（达到同意答辩线）', line='是（80.0 ≥ 75）', concl='达到同意答辩线（单份）')
        self.assertEqual(checker.check(rep), ([], []))
        self.assertEqual(checker.detect_profile(rep), 'zstu-professional')
    def test_section4_type_name_mismatch(self):
        bad = full_zstu_report(kind='调研报告', sec4_rows=PRO['应用研究'])
        self.assertTrue(checker.check(bad)[0])
    def test_weights_differ_from_academic(self):
        # 90/60/60/90 weighs 67.5 on the professional form (触发加审) but 75 on the academic form.
        self.assertEqual(zexpected(PRO['产品研发'], (90, 60, 60, 90))[0], Decimal('67.5'))
        wrong = preport((90, 60, 60, 90), kind='产品研发', total=75, band='75至不足85分', line='是', concl='达到同意答辩线')
        self.assertTrue(checker.check(wrong)[0])
    def test_each_type(self):
        for kind in checker.ZSTU_TYPES: self.assertFalse(checker.check(preport(kind=kind))[0], kind)
    def test_unknown_type(self): self.assertTrue(checker.check(preport(kind='案例分析'))[0])
    def test_rows_must_match_type(self):
        # 应用研究 row names under a declared 调研报告 type: the B and C rows do not match.
        self.assertTrue(checker.check(zreport(rows=PRO['应用研究'], kind='调研报告'))[0])
    def test_p0(self): self.assertTrue(checker.check(preport(p0='是'))[0])
    def test_template_unfilled(self): self.assertTrue(checker.check(fenced('- 论文类型：'))[0])


class CheckerCli(unittest.TestCase):
    def run_cli(self, text, *args):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / 'report.md'
            path.write_text(text, encoding='utf-8')
            return subprocess.run([sys.executable, str(ROOT / 'skills/review-masters-thesis-blind/scripts/check_review_consistency.py'), str(path), *args], capture_output=True, text=True)

    def test_profile_flag(self):
        self.assertEqual(self.run_cli(zreport(), '--profile', 'zstu-academic').returncode, 0)
        self.assertEqual(self.run_cli(zreport(), '--profile', 'internal').returncode, 1)
        self.assertEqual(self.run_cli(preport(), '--profile', 'zstu-professional').returncode, 0)
        self.assertEqual(self.run_cli(preport(), '--profile', 'zstu-academic').returncode, 1)

    def test_usage(self):
        self.assertEqual(self.run_cli('局部预审').returncode, 1)
        script = ROOT / 'skills/review-masters-thesis-blind/scripts/check_review_consistency.py'
        self.assertEqual(subprocess.run([sys.executable, str(script)], capture_output=True).returncode, 2)


class SchoolProfileAndValidator(unittest.TestCase):
    def test_sources_listed(self):
        body, listed = PROFILE.read_text(encoding='utf-8').split('## 来源清单')
        all_bodies = '\n'.join([body, ZSTU_ACADEMIC_FORM.read_text(encoding='utf-8'), ZSTU_PRO_FORM.read_text(encoding='utf-8')])
        cited = {int(n) for n in re.findall(r'来源\s*(\d+)', all_bodies)}
        have = {int(n) for n in re.findall(r'(?m)^(\d+)\.\s', listed)}
        self.assertTrue(cited); self.assertLessEqual(cited, have); self.assertEqual(have, set(range(1, len(have) + 1)))

    def test_heuristics_stay_out_of_school_profile(self):
        # The school profile quotes official documents only; experience-based guidance lives in the self-check.
        joined = '\n'.join(p.read_text(encoding='utf-8') for p in ZSTU_DOCS)
        for word in ('经验总结', '经验参考', '小红书', '3～5'):
            self.assertNotIn(word, joined)
        self.assertIn('不是任何学校的规定', SELF_CHECK.read_text(encoding='utf-8'))

    def test_zstu_docs_match_checker(self):
        acad_text = ZSTU_ACADEMIC_FORM.read_text(encoding='utf-8')
        pro_text = ZSTU_PRO_FORM.read_text(encoding='utf-8')
        prof_text = PROFILE.read_text(encoding='utf-8')
        for name, letter, shown, _ in checker.ZSTU_ROWS:
            self.assertIn(f'{name}（{letter}）', acad_text)
            self.assertIn(shown, acad_text)
        for kind, rows in checker.ZSTU_PRO_ROWS.items():
            self.assertIn(kind, pro_text)
            for name, _, _, _ in rows:
                self.assertIn(name, pro_text)
        for _, _, decision in checker.ZSTU_BANDS:
            self.assertIn(decision, prof_text)

    def test_self_check_uses_semantic_dimensions(self):
        sec6 = SELF_CHECK.read_text(encoding='utf-8').split('## 6. 送审前自查清单', 1)[1]
        for line in sec6.splitlines():
            if re.match(r'^\|\s*\d+\s*\|', line):
                cols = [c.strip() for c in line.strip('|').split('|')]
                self.assertFalse(re.search(r'\b[ABCD]\b', cols[2]), f'Ambiguous letter in self-check row: {line}')

    def test_bundle_entry_lists_every_skill(self):
        # Clients that install the repository as one skill need a top-level SKILL.md routing to all sub-skills.
        listed = set(re.findall(r'skills/([\w.-]+)/SKILL\.md', (ROOT / 'SKILL.md').read_text(encoding='utf-8')))
        self.assertEqual(listed, {p.name for p in (ROOT / 'skills').iterdir() if p.is_dir()})

    def test_shared_discipline_and_statuses(self):
        skill_dirs = sorted(p for p in (ROOT / 'skills').iterdir() if p.is_dir())
        disciplines = []
        for d in skill_dirs:
            txt = (d / 'SKILL.md').read_text(encoding='utf-8')
            m = re.search(r'(?ms)^## 通用审查纪律\n(.*?)(?=^## |\Z)', txt)
            self.assertIsNotNone(m, d.name)
            disciplines.append(m.group(1).strip())
        self.assertEqual(len(set(disciplines)), 1, '通用审查纪律 drifted across skills')
        statuses = ('SUPPORTED', 'SUPPORTED_WITH_BOUNDARY', 'INSUFFICIENT_EVIDENCE', 'CONTRADICTED', 'NOT_CHECKED')
        for p in [*[d / 'SKILL.md' for d in skill_dirs], ROOT / 'skills/review-masters-thesis-blind/references/review-rubric.md', TEMPLATE, ROOT / 'skills/review-masters-thesis-blind/references/thesis-facts.md']:
            txt = p.read_text(encoding='utf-8')
            for st in statuses:
                self.assertIn(st, txt, f'{st} missing in {p.name}')

    def test_installer_knows_every_skill(self):
        inst = (ROOT / 'install.sh').read_text(encoding='utf-8')
        for d in (ROOT / 'skills').iterdir():
            if d.is_dir():
                self.assertIn(d.name, inst)

    def test_validate(self):
        self.assertEqual(subprocess.run([sys.executable, str(ROOT / 'scripts/validate_skills.py')], capture_output=True).returncode, 0)

    def test_validator_edge_cases(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t) / 'repo'
            shutil.copytree(ROOT / 'skills', tmp / 'skills')
            shutil.copy2(ROOT / 'SKILL.md', tmp / 'SKILL.md')
            # Ignored hidden files and multiline YAML frontmatter with license should pass.
            (tmp / 'skills/.DS_Store').write_bytes(b'mac')
            skill_md = tmp / 'skills/review-thesis-system-audit/SKILL.md'
            body = skill_md.read_text(encoding='utf-8').split('---\n', 2)[2]
            skill_md.write_text('---\nname: review-thesis-system-audit\nlicense: MIT\ndescription: >-\n  第一行描述。\n  第二行描述。\n---\n' + body, encoding='utf-8')
            errs, count = validator.validate(tmp)
            self.assertEqual((errs, count), ([], 5))
            # Orphan reference file and broken reference link must fail.
            (tmp / 'skills/review-thesis-system-audit/references/orphan.md').write_text('# orphan\n[bad](missing.md)\n', encoding='utf-8')
            errs, _ = validator.validate(tmp)
            self.assertTrue(any('unreferenced file' in e for e in errs))
            self.assertTrue(any('broken link missing.md' in e for e in errs))


class ManuscriptInspector(unittest.TestCase):
    def test_clean_markdown_and_citations(self):
        with tempfile.TemporaryDirectory() as t:
            md = Path(t) / 'blind.md'
            md.write_text('\n'.join([
                '作者姓名：***',
                '指导教师：___',
                '# 第1章 绪论',
                '相关研究见文献[1]与[2, 3]。',
                '# 参考文献',
                '[1] Zhang. Paper A. 2024.',
                '[2] Li. Paper B. 2024.',
                '[3] Wang. Paper C. 2025.',
            ]), encoding='utf-8')
            res = inspector.inspect(md, redact_terms=('张三',), check_citations=True, with_outline=True)
            self.assertEqual(res['leaks'], [])
            self.assertEqual(res['citations']['missing_in_bib'], [])
            self.assertEqual(res['citations']['uncited_in_bib'], [])
            self.assertEqual(len(res['outline']), 2)

    def test_markdown_leaks_and_citation_mismatch(self):
        with tempfile.TemporaryDirectory() as t:
            md = Path(t) / 'leaky.md'
            md.write_text('\n'.join([
                '作者姓名：张三',
                '本文作者在文献[1]中提出基础框架[4]，本文代码见 https://github.com/alice/secret 。',
                '## 致谢',
                '感谢老师。',
                '## 攻读硕士学位期间发表的学术论文',
                '## 参考文献',
                '[1] Paper 1.',
                '[2] Paper 2.',
            ]), encoding='utf-8')
            res = inspector.inspect(md, redact_terms=('张三',), check_citations=True)
            kinds = {item['kind'] for item in res['leaks']}
            self.assertIn('封面/个人信息栏未隐去', kinds)
            self.assertIn('盲审应隐去章节/栏目', kinds)
            self.assertIn('自引措辞', kinds)
            self.assertIn('疑似本文/个人代码仓库链接', kinds)
            self.assertIn('指定敏感词', kinds)
            self.assertEqual(res['citations']['missing_in_bib'], [4])
            self.assertEqual(res['citations']['uncited_in_bib'], [2])

    def test_docx_metadata_headers_and_comments(self):
        with tempfile.TemporaryDirectory() as t:
            docx = Path(t) / 'thesis.docx'
            with zipfile.ZipFile(docx, 'w') as zf:
                zf.writestr('docProps/core.xml', '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:creator>Alice</dc:creator><cp:lastModifiedBy>Bob</cp:lastModifiedBy></cp:coreProperties>')
                zf.writestr('word/header1.xml', '<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:r><w:t>某大学智能信息实验室</w:t></w:r></w:p></w:hdr>')
                zf.writestr('word/comments.xml', '<w:comments xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:comment><w:p><w:r><w:t>请李教授复核此处</w:t></w:r></w:p></w:comment></w:comments>')
                zf.writestr('word/document.xml', '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>致谢</w:t></w:r></w:p></w:body></w:document>')
            res = inspector.inspect(docx, redact_terms=('李教授',))
            locs = {item['location'] for item in res['leaks']}
            self.assertIn('docProps/core.xml:creator', locs)
            self.assertIn('docProps/core.xml:lastModifiedBy', locs)
            self.assertIn('word/header1.xml', locs)
            self.assertIn('word/comments.xml', locs)
            self.assertIn('word/document.xml:L1', locs)

    def test_tex_project_ignores_comments_and_checks_bib(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / 'chapters').mkdir()
            (root / 'chapters/intro.tex').write_text('\\chapter{绪论}\n方法对比见~\\cite{k1,missing_k}。\n', encoding='utf-8')
            (root / 'main.tex').write_text('% \\author{被注释掉的姓名}\n\\advisor{王导师}\n\\input{chapters/intro}\n', encoding='utf-8')
            (root / 'refs.bib').write_text('@article{k1, title={A}}\n@inproceedings{unused_k, title={B}}\n', encoding='utf-8')
            res = inspector.inspect(root / 'main.tex', check_citations=True)
            self.assertEqual(len(res['leaks']), 1)
            self.assertIn('\\advisor', res['leaks'][0]['location'])
            self.assertEqual(res['citations']['missing_in_bib'], ['missing_k'])
            self.assertEqual(res['citations']['uncited_in_bib'], ['unused_k'])

    def test_pdf_metadata_and_not_checked_fallback(self):
        with tempfile.TemporaryDirectory() as t:
            pdf = Path(t) / 'sample.pdf'
            pdf.write_bytes(b'%PDF-1.4\n1 0 obj\n<< /Author (Zhang San) /Creator (LaTeX with hyperref) >>\nendobj\n')
            with mock.patch.object(inspector.shutil, 'which', return_value=None), mock.patch.dict(sys.modules, {'pypdf': None}):
                res = inspector.inspect(pdf, check_citations=True)
            self.assertEqual(res['text_extraction'], 'NOT_CHECKED')
            self.assertEqual([i['location'] for i in res['leaks']], ['PDF/Author'])
            warn_kinds = {w['kind'] for w in res['warnings']}
            self.assertIn('PDF正文未提取', warn_kinds)
            self.assertIn('生成工具元数据（请确认未含单位/个人）', warn_kinds)
            self.assertEqual(res['citations']['status'], 'NOT_CHECKED')

    def test_false_positive_and_leak_tuning(self):
        with tempfile.TemporaryDirectory() as t:
            md = Path(t) / 'paper.md'
            md.write_text('\n'.join([
                '# 第1章 绪论',
                '模型支持个人简历抽取任务。',
                '本文暂未包含后记。',
                '实验基于开源框架 https://github.com/pytorch/pytorch 搭建。',
            ]), encoding='utf-8')
            res = inspector.inspect(md)
            self.assertEqual(res['leaks'], [])
            self.assertTrue(any('外部代码仓库链接' in w['kind'] for w in res['warnings']))

            leaky = Path(t) / 'leaky2.md'
            leaky.write_text('\n'.join([
                '我们在文献[2]中提出了初版方案。',
                '本研究受国家自然科学基金（No. 62171234）资助。',
            ]), encoding='utf-8')
            res2 = inspector.inspect(leaky)
            kinds = {item['kind'] for item in res2['leaks']}
            self.assertIn('自引措辞', kinds)
            self.assertIn('基金/资助项目编号', kinds)

    def test_docx_revisions_rels_custom_and_nested_dedup(self):
        with tempfile.TemporaryDirectory() as t:
            docx = Path(t) / 'rev.docx'
            with zipfile.ZipFile(docx, 'w') as zf:
                zf.writestr('docProps/custom.xml', '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"><property name="作者学院"><lpwstr>信息学院</lpwstr></property></Properties>')
                zf.writestr('word/_rels/document.xml.rels', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="https://github.com/alice/my-thesis" TargetMode="External"/><Relationship Id="rId2" Target="https://github.com/pytorch/pytorch" TargetMode="External"/></Relationships>')
                zf.writestr('word/document.xml', '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:del><w:r><w:delText>陈导师修订删除</w:delText></w:r></w:del><w:r><w:txbxContent><w:p><w:r><w:t>致谢</w:t></w:r></w:p></w:txbxContent></w:r></w:p></w:body></w:document>')
            res = inspector.inspect(docx, redact_terms=('陈导师', 'alice'))
            locs = [item['location'] for item in res['leaks']]
            self.assertIn('docProps/custom.xml:作者学院', locs)
            self.assertIn('word/document.xml(修订删除)', locs)
            self.assertIn('word/_rels/document.xml.rels', locs)
            # Nested textbox paragraph should appear once, not duplicated on outer <w:p>.
            self.assertEqual(locs.count('word/document.xml:L1'), 1)
            self.assertTrue(any('超链接指向外部代码仓库' in w['kind'] for w in res['warnings']))

    def test_tex_nested_braces_subdir_bib_and_duplicates(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / 'chapters').mkdir()
            (root / 'bib').mkdir()
            (root / 'build').mkdir()
            (root / 'backup_old.tex').write_text('\\author{旧草稿作者}\n', encoding='utf-8')
            (root / 'build/out.tex').write_text('\\author{构建缓存作者}\n', encoding='utf-8')
            (root / 'main.tex').write_text(
                '\\documentclass{ctexart}\n'
                '\\author{张三\\textsuperscript{1}}\n'
                '\\thanks{Supported by \\textbf{NSFC 62171234}.}\n'
                '\\input{chapters/ch1}\n'
                '\\nocite{k_nocite}\n'
                '\\bibliography{bib/refs}\n',
                encoding='utf-8',
            )
            (root / 'chapters/ch1.tex').write_text('\\chapter{绪论}\n见\\cite{k1}。\n', encoding='utf-8')
            (root / 'bib/refs.bib').write_text(
                '% @article{commented_key, title={Ignored}}\n'
                '@article{k1, title={A}}\n'
                '@article{k1, title={Duplicate}}\n'
                '@misc{k_nocite, title={B}}\n',
                encoding='utf-8',
            )
            res = inspector.inspect(root, check_citations=True)
            meta_locs = {item['location'] for item in res['leaks'] if item['kind'] == '元数据/信息字段'}
            self.assertIn('main.tex:\\author', meta_locs)
            self.assertIn('main.tex:\\thanks', meta_locs)
            self.assertFalse(any('旧草稿作者' in i['detail'] or '构建缓存作者' in i['detail'] for i in res['leaks']))
            self.assertEqual(res['citations']['missing_in_bib'], [])
            self.assertEqual(res['citations']['uncited_in_bib'], [])
            self.assertEqual(res['citations']['duplicate_bib_keys'], ['k1'])

    def test_pdf_escaped_parens_and_empty_pages_warning(self):
        with tempfile.TemporaryDirectory() as t:
            pdf = Path(t) / 'scan.pdf'
            pdf.write_bytes(b'%PDF-1.4\n1 0 obj\n<< /Author (Zhang \\(San\\)) >>\nendobj\n')
            fake_pdfinfo = subprocess.CompletedProcess(['pdfinfo'], 0, stdout='Pages: 3\n', stderr='')
            fake_pdftotext = subprocess.CompletedProcess(['pdftotext'], 0, stdout='第1页正文\f\f第3页正文\f', stderr='')

            def fake_which(name):
                return f'/usr/bin/{name}' if name in ('pdfinfo', 'pdftotext') else None

            def fake_run(cmd, **kwargs):
                return fake_pdfinfo if cmd[0] == 'pdfinfo' else fake_pdftotext

            with mock.patch.object(inspector.shutil, 'which', side_effect=fake_which), mock.patch.object(inspector.subprocess, 'run', side_effect=fake_run):
                res = inspector.inspect(pdf)
            self.assertEqual(res['text_extraction'], 'CHECKED')
            self.assertEqual([i['detail'] for i in res['leaks']], ['Zhang (San)'])
            self.assertTrue(any('疑似图片/扫描页' in w['kind'] and '第 2 页' in w['detail'] for w in res['warnings']))

    def test_package_release_builds_clean_archives(self):
        with tempfile.TemporaryDirectory() as t:
            artifacts = packager.build_archives(ROOT, Path(t), version='0.5.1')
            self.assertEqual(len(artifacts), 5)
            for item in artifacts:
                self.assertTrue(item['name'].endswith('-v0.5.1.zip'))
                self.assertEqual(len(item['sha256']), 64)
                with zipfile.ZipFile(item['path']) as zf:
                    names = zf.namelist()
                    self.assertFalse(any('__pycache__' in n or '.DS_Store' in n for n in names))
            bad = subprocess.run([sys.executable, str(ROOT / 'scripts/package_release.py'), '--out-dir', t, '--verify-tag', 'v9.9.9'], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)

    def test_cli_exit_codes(self):
        script = str(ROOT / 'skills/review-masters-thesis-blind/scripts/check_blind_manuscript.py')
        with tempfile.TemporaryDirectory() as t:
            clean = Path(t) / 'clean.md'
            leaky = Path(t) / 'leaky.md'
            clean.write_text('# 第1章\n正文。\n', encoding='utf-8')
            leaky.write_text('# 致谢\n感谢。\n', encoding='utf-8')
            self.assertEqual(subprocess.run([sys.executable, script, str(clean)], capture_output=True).returncode, 0)
            self.assertEqual(subprocess.run([sys.executable, script, str(leaky)], capture_output=True).returncode, 1)
            self.assertEqual(subprocess.run([sys.executable, script, str(Path(t) / 'missing.md')], capture_output=True).returncode, 2)


if __name__ == '__main__':
    unittest.main()
