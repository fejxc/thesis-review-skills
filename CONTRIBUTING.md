# Contributing / 贡献指南

- 保持五项技能职责清晰，优先修改现有技能，不重复添加路由。
- 使用标准 `SKILL.md` YAML 元数据；详细规则放在 skill-local `references/`，不依赖其他技能安装。
- 使用匿名合成案例测试，禁止提交私人论文、真实审稿记录、凭据或未获授权的材料。
- 不将内部评分规则描述成学校官方规则；说明适用边界。
- 提交前运行 `python3 scripts/validate_skills.py` 和 `python3 -m unittest discover -s tests -v`，并说明未实测的客户端。
