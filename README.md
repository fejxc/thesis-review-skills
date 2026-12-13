# Thesis Review Skills · 学位论文审查技能包

[English](README.en.md) · v0.5.0 · MIT

面向计算机及相关学科硕士论文的五项独立 Agent Skills。让 AI 从研究问题、创新贡献、实验可信度、跨章逻辑和系统实现出发，给出有证据位置、修改优先级及验收条件的审查意见，而不只是语言润色。

**适用范围**：计算机科学与技术、电子信息等学科的学术型和专业型硕士论文，覆盖机器学习与深度学习实验、信息检索、自然语言处理、计算机视觉、软件与系统研发等类型。其他学科应按其研究方法和学位标准适配。

## 五项技能

| 技能 | 何时使用 |
|---|---|
| [整体性审查](skills/review-thesis-integrity/SKILL.md) | 摘要、绪论、综述、创新、主线等 L0–L11 分层检查 |
| [实验证据审计](skills/review-thesis-evidence-audit/SKILL.md) | 核查指标、基线、数据泄漏、统计、消融与复现 |
| [跨章节一致性](skills/review-thesis-crosschapter-consistency/SKILL.md) | 查找前后矛盾、结论越界及贡献—证据断裂 |
| [模拟盲审](skills/review-masters-thesis-blind/SKILL.md) | 完整论文的分项评分与整改建议，可按学校评阅表评分；材料不足仅预审 |
| [系统实现审计](skills/review-thesis-system-audit/SKILL.md) | 核验设计、代码、运行、测试和性能是否相符 |

## 按学校评阅表模拟盲审

模拟盲审默认使用通用五项内部标准，它不是任何学校的官方标准。技能包以“学校配置”收录学校公开发布的评阅表和通过规则，目前包含**浙江理工大学**（入口 [`zstu-review-profile.md`](skills/review-masters-thesis-blind/references/zstu-review-profile.md)，按学位类型分别加载 [`zstu-academic-form.md`](skills/review-masters-thesis-blind/references/zstu-academic-form.md) 或 [`zstu-professional-form.md`](skills/review-masters-thesis-blind/references/zstu-professional-form.md)）：

- **学术型硕士**：四项加权评分表，选题与综述 20%、研究方案/实验设计/数据处理与结论 30%、严谨性与写作 20%、学术成果 30%；总分 75 分以上视为同意答辩。
- **盲审通过规则**：两份平均不低于 75 分且单份均不低于 70 分，以及加审、复审和再次送审的条件；并给出单份模拟评分对应的风险区间。
- **专业型硕士**（电子信息等工程类）：五类论文（应用研究、产品研发、工程设计、工程／项目管理、调研报告）各自的四项加权评分表，选题与综述 10%、内容与方法 45%、成果 30%、写作规范 15%；总分 75 分以上同样视为同意答辩。
- **送审前硬门槛**：查重复制比、盲审版匿名要求、预答辩，可在评分前预检。
- **报告替换块与检查器口径**：`--profile zstu-academic` 或 `--profile zstu-professional`。

配置只引用学校公开发布的文件并逐条标注来源和核实日期；与现行文件不一致时以学校文件为准。未取得原文的事项在配置中列明。其他学校可按相同结构补充配置。

技能包另附一份**送审前自查清单**（[`pre-submission-self-check.md`](skills/review-masters-thesis-blind/references/pre-submission-self-check.md)）：作者视角的经验性清单，已标明不是学校规定。它把四类高风险情况、研究逻辑链、创新成立五问和 21 项自查对应到评阅表项目与负责核验的技能；其中的参考数量只作提示，不作为扣分依据。

## 安装

两种方式任选其一。不要在同一台机器上重复使用，否则子技能会被发现两次。

**整包安装**：在支持“从仓库地址安装技能”且允许多文件来源的客户端里，直接填写本仓库地址。仓库根目录的 `SKILL.md` 是入口，客户端把整个仓库装成一个技能，由入口按任务分发到五个子技能。

注意：PopAgent 等客户端要求安装来源里**恰好有一个 SKILL.md**，会拒绝多技能仓库。这类客户端请改用下面的分开安装，或到 [Releases](https://github.com/fejxc/thesis-review-skills/releases) 下载单个技能的压缩包（压缩包顶层就是该技能目录，含一个 SKILL.md）。

**分开安装**：下载或克隆仓库后，在仓库根目录运行（路径以实际 Agent 配置为准）：

```bash
# 安装全部五个，各自成为独立技能
bash install.sh "$HOME/.agents/skills"
# 或仅安装某一个
bash install.sh "$HOME/.agents/skills" review-masters-thesis-blind
```

也可以手动复制 `skills/` 中所需的技能目录到 Agent 的技能根目录。安装器适用于 Bash 环境（macOS/Linux/WSL），默认不覆盖已有目录；需要升级已安装副本时可加 `--update`（如 `bash install.sh --update "$HOME/.agents/skills"`，仍拒绝覆盖符号链接）。技能使用开放的 [Agent Skills 格式](https://agentskills.io/specification)，具体自动发现、工具权限和子 Agent 能力取决于客户端；没有原生支持时可手动提供 `SKILL.md` 及其引用文件。未实测所有客户端。

## 使用示例

- “审查这份论文的摘要，按 L2 输出，不给全文评分。”
- “核对第三章主实验的对照公平性、消融和统计结论，列出证据位置。”
- “对照摘要、技术章节和结论，输出主张—证据—最小修改矩阵。”
- “按浙江理工大学学术型硕士评阅表模拟盲审，先做盲审版匿名预检。”
- “先按送审前自查清单过一遍，再按浙江理工大学专业型（应用研究类）评阅表模拟盲审。”
- “只读审计系统章节，对照源码和测试记录，不运行服务。”

综合评审建议以模拟盲审为入口，必要时补充专项技能。单项问题优先用对应专项，避免重复输出。评分只是内部诊断，不能代替实际评阅或预测通过率。

## 输出与证据纪律

每条重要意见尽量包含证据位置、证据状态、P0–P3 风险、最小修复与验收标准。区分实际读取、论文自述、原始证据及未核验材料；没有完整论文不生成全文分数。默认只读，不擅自重跑实验、上传稿件或修改资产。

## 隐私与验证

不随仓库发布真实论文、私有研究记录或凭据。`thesis-facts.md` 为公开空白模板，复制到仓库外私有工作区后填写。学校配置只收录公开规定，不含个人或论文信息。不要把敏感材料提交 Git 或未经授权交给外部模型。`.gitignore` 不是安全边界。

```bash
python3 -m unittest discover -s tests -v
python3 scripts/validate_skills.py
# 盲审稿件的只读匿名、大纲与引用交叉预检（支持 .docx/.tex/.md/.pdf 元数据；PDF 正文需 pdftotext 或 pypdf）
python3 skills/review-masters-thesis-blind/scripts/check_blind_manuscript.py /path/to/thesis_blind.pdf --redact-term 姓名 --check-citations --outline
# 评分报告的字段一致性检查（Python 3.9+）；默认按报告内容识别评分口径，也可用 --profile 指定
python3 skills/review-masters-thesis-blind/scripts/check_review_consistency.py /path/to/report.md
python3 skills/review-masters-thesis-blind/scripts/check_review_consistency.py /path/to/report.md --profile zstu-academic
```

检查器只验证结构和显式评分规则，不判断论文创新性、证据真实性或正式盲审结果。未收录检查器口径的学校评阅表不套用这些口径，需人工核对。

## 贡献与许可

欢迎提交通用审查规则、新的学校配置、匿名合成案例和测试。见 [贡献指南](CONTRIBUTING.md) 和 [变更记录](CHANGELOG.md)。本仓库采用 [MIT 许可证](LICENSE)。
