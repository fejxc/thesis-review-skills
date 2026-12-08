# Thesis Review Skills · 学位论文审查技能包

[English](README.en.md) · v0.2.0 · MIT（拟采用，发布前确认授权）

面向计算机及相关学科硕士论文的五项独立 Agent Skills。让 AI 从研究问题、创新贡献、实验可信度、跨章逻辑和系统实现出发，给出有证据位置、修改优先级及验收条件的审查意见，而不只是语言润色。

**适用范围**：计算机技术、人工智能、机器学习、软件工程、信息检索等；保留法律类案检索专项指南，但不要求其他论文采用召回—重排结构。其他学科应按其研究方法和学位标准适配。

## 五项技能

| 技能 | 何时使用 |
|---|---|
| [整体性审查](skills/review-thesis-integrity/SKILL.md) | 摘要、绪论、综述、创新、主线等 L0–L11 分层检查 |
| [实验证据审计](skills/review-thesis-evidence-audit/SKILL.md) | 核查指标、基线、数据泄漏、统计、消融与复现 |
| [跨章节一致性](skills/review-thesis-crosschapter-consistency/SKILL.md) | 查找前后矛盾、结论越界及贡献—证据断裂 |
| [模拟盲审](skills/review-masters-thesis-blind/SKILL.md) | 完整论文的内部五项评分与整改建议；材料不足仅预审 |
| [系统实现审计](skills/review-thesis-system-audit/SKILL.md) | 核验设计、代码、运行、测试和性能是否相符 |

## 快速安装

下载或克隆仓库后，在仓库根目录运行（路径以实际 Agent 配置为准）：

```bash
# 安装全部
bash install.sh "$HOME/.agents/skills"
# 或仅安装某一个
bash install.sh "$HOME/.agents/skills" review-masters-thesis-blind
```

也可以手动复制 `skills/` 中所需的技能目录到 Agent 的技能根目录。安装器适用于 Bash 环境（macOS/Linux/WSL），不会覆盖已有目录。升级时先备份旧目录，再手动替换。技能使用开放的 [Agent Skills 格式](https://agentskills.io/specification)，具体自动发现、工具权限和子 Agent 能力取决于客户端；没有原生支持时可手动提供 `SKILL.md` 及其引用文件。未实测所有客户端。

## 使用示例

- “审查这份论文的摘要，按 L2 输出，不给全文评分。”
- “核对第三章主实验的对照公平性、消融和统计结论，列出证据位置。”
- “对照摘要、技术章节和结论，输出主张—证据—最小修改矩阵。”
- “按学校评分表模拟盲审，先说明完整性与未核验材料。”
- “只读审计系统章节，对照源码和测试记录，不运行服务。”

综合评审建议以模拟盲审为入口，必要时补充专项技能。单项问题优先用对应专项，避免重复输出。评分只是内部诊断，不能代替实际评阅或预测通过率。

## 输出与证据纪律

每条重要意见尽量包含证据位置、证据状态、P0–P3 风险、最小修复与验收标准。区分实际读取、论文自述、原始证据及未核验材料；没有完整论文不生成全文分数。默认只读，不擅自重跑实验、上传稿件或修改资产。

## 隐私与验证

不随仓库发布真实论文、私有研究记录或凭据。`thesis-facts.md` 为公开空白模板，复制到仓库外私有工作区后填写。不要把敏感材料提交 Git 或未经授权交给外部模型。`.gitignore` 不是安全边界。

```bash
python3 -m unittest discover -s tests -v
python3 scripts/validate_skills.py
# 默认内部评分报告的字段一致性检查（Python 3.9+）
python3 skills/review-masters-thesis-blind/scripts/check_review_consistency.py /path/to/report.md
```

检查器只验证结构和显式评分规则，不判断论文创新性、证据真实性或正式盲审结果。学校评分标准优先，自定义评分报告不套用默认检查器。

## 贡献与许可

欢迎提交通用审查规则、匿名合成案例和测试。见 [贡献指南](CONTRIBUTING.md) 和 [变更记录](CHANGELOG.md)。本发行候选附 MIT 许可证文本，仓库权利人应在发布前确认有权采用该许可。
