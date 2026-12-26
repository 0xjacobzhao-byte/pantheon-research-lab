<div align="center">
  <img src="frontend/public/pantheon.webp" width="64" alt="Pantheon Research" />
  <h1>Pantheon Research Lab</h1>
  <strong>面向可信金融 AI 的开源工具集</strong>
  <p>核对财务数据 · 追溯引文出处 · 比较模型判断</p>
</div>

[English](README.md) · [Skills](#skills) · [安装](#安装) · [Python 工具](#python-工具) · [示例](#示例) · [核验方法与限制](docs/verification.md) · [参与贡献](#参与贡献)

**引文一字不差，旁边的数字仍可能出错。** 本项目提供三个免费的 Agent Skills 和一套轻量 Python 工具，帮助你在采用一份研究之前发现这类错误。

```text
原文   FY2025 revenue increased 12.3%. FY2025 operating margin reached 18.5%.
笔记   FY2025 revenue grew 21.3%. FY2025 operating margin reached 18.5%.
       "FY2025 revenue increased 12.3%. FY2025 operating margin reached 18.5%."

引文           与原文逐字一致
营收增速       21.3% 对 12.3%   不符
营业利润率     18.5% 对 18.5%   一致
```

## Skills

| Skill | 你提供 | 你得到 |
| --- | --- | --- |
| [financial-claim-verification](skills/financial-claim-verification/SKILL.md) | 一份笔记或 AI 回答，以及对应原文 | 逐条核对结果、重新计算的衍生数字、尚未核对的内容清单 |
| [macro-regime-analysis](skills/macro-regime-analysis/SKILL.md) | 注明日期的宏观与市场数据，或使用联网搜索 | 对当前宏观环境的判断，并列出支持与相反的证据 |
| [equity-valuation-review](skills/equity-valuation-review/SKILL.md) | 已有的目标价或投资逻辑 | 一页复核意见，涵盖方法是否适用、证据是否独立、敏感性以及多空两方理由 |

无需 Pantheon 账户、API 密钥或付费数据。粘贴自己的材料即可使用，联网搜索为可选项。Skill 说明以英文编写，回答会使用你提问的语言。安装后可以这样提问：

> 对照下面的财报摘录，核对这份笔记里的每个数字和引文，并列出无法核对的内容。

> 复核这个目标价。估值主要取决于哪两三个假设？几种方法是否真的相互独立？

## 安装

**Claude Code**

```text
/plugin marketplace add 0xjacobzhao-byte/pantheon-research-lab
/plugin install pantheon-research-skills@pantheon-research-lab
```

**Codex CLI**

```sh
codex plugin marketplace add 0xjacobzhao-byte/pantheon-research-lab
codex plugin add pantheon-research-skills@pantheon-research-lab
```

**其他支持 Agent Skills 的客户端**，或只安装其中一个 Skill，可使用第三方安装工具 [skills](https://github.com/vercel-labs/skills)，按需安装：

```sh
npx skills add 0xjacobzhao-byte/pantheon-research-lab --skill financial-claim-verification
npx skills add 0xjacobzhao-byte/pantheon-research-lab --skill macro-regime-analysis
npx skills add 0xjacobzhao-byte/pantheon-research-lab --skill equity-valuation-review
```

该安装工具会发送匿名使用数据，在命令前加上 `DISABLE_TELEMETRY=1` 即可关闭。Skills 本身不含遥测。

**手动安装。** 将 [skills](skills) 下的文件夹复制到 `~/.claude/skills/`（Claude Code）或 `~/.agents/skills/`（Codex）。每个文件夹均可单独使用。如果客户端没有自动调用，请直接说出 Skill 名称。

插件只包含这三个 Skills，不会安装仓库中的 Python 工具和早期演示。

## Python 工具

使用 Python 3.11 或 3.12，在 macOS 或 Linux 终端中执行以下命令。全程在本地运行，无需密钥、模型推理或数据库。

```sh
git clone https://github.com/0xjacobzhao-byte/pantheon-research-lab.git
cd pantheon-research-lab
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python examples/research_audit.py
```

```text
Model B · citation anchored
  revenue growth  21.3% vs 12.3%  discrepancy
  operating margin  18.5% vs 18.5%  match
Model C · citation not_found
```

<picture>
  <source media="(max-width: 560px)" srcset="assets/audit-mobile.png" />
  <img src="assets/research-audit.png" alt="本地核验界面显示，模型 B 的引文可定位，但其营收增速为 21.3%，原文为 12.3%。营业利润率均为 18.5%。" />
</picture>

模型 B 引用了原文，却将营收增速写错。模型 C 的两个数字均与原文相符，但找不到它给出的引文。三份回答对企业经营质量的判断也有分歧，原文还缺少分部数据。复核时应分别处理这些问题。

### Python API

```python
from pantheon_lab import EvidencePack, audit_claims, bind_quote, compare_research
from pantheon_lab.demo import sample

data = sample()
pack = EvidencePack(data["evidence"])
text = pack.payload["text"]
response = data["responses"][1]

print(pack.verify(response["evidence_hash"]))  # matched
print(bind_quote(text, response["quote"]).span)  # (0, 70)
checks = audit_claims(response["research"], text, quote=response["quote"])
print([item["status"] for item in checks["findings"]])  # ['discrepancy', 'match']
print(checks["coverage"]["unresolved"])  # []
report = compare_research(data["responses"], evidence=pack)
print(report["disagreement_matrix"][0]["factor"])  # business_quality
```

核对程序只识别少量英文财务指标。自 1.1.0 起，未能识别的句子会逐条列出并要求复核，单个数字相符不再代表整份文件通过。详见[覆盖范围](docs/verification.md#coverage)。

| 可运行示例 | 核验内容 | 需要人工判断的事项 |
| --- | --- | --- |
| [证据完整性](examples/verify_evidence.py) | 重算 JSON 摘要，检查缺失字段和时效 | 来源是否真实、模型是否实际收到材料 |
| [引文定位](examples/verify_citations.py) | 唯一匹配引文，返回原文及字符位置 | 原文是否支持分析结论 |
| [财务数字核对](examples/verify_financial_claims.py) | 对齐英文短文中的正负号、单位、财务指标和明确的报告期 | 公司主体、隐含期间、因果关系和衍生计算 |
| [多模型比较](examples/compare_models.py) | 比较分项判断、置信度差异、风险提示和证据缺口 | 一致程度无法衡量准确率或给模型排名 |

## 示例

**导入自己的回答。** 导出模板，在本地编辑回答字段，再生成 JSON 报告。请保留原始证据标识，替换材料前先阅读[输入规范](docs/verification.md)。

```sh
python examples/research_audit.py --template > bundle.json
python examples/research_audit.py --file bundle.json --json > report.json
```

**查看历史示例。** 在仓库根目录运行 `python backend/compare.py --case NVDA`。将股票代码改为 `MA` 可查看证据不足的情况，改为 `BTC` 可查看某个模型缺少回答时的处理方式。NVDA 和 MA 可根据样本重算摘要，BTC 只能比对所报标识。示例不代表模型评测成绩。

**使用网页工作区。** 使用较新版本的 Docker Compose，无需创建 `.env`。运行 `docker compose up --build` 后打开[本地工作区](http://localhost:5173)，切换模型、检查引文或导出 JSON。选择 **Five models** 查看历史示例，选择 **Examples** 浏览其他功能。也可分别启动[后端](backend/README.md)与[前端](frontend/README.md)。

引文边界检查与 JSON 哈希函数源于睿博研究的投研工程实践。Lab 对财务数字归一化做了调整，严格区分正负号，采用十进制精确比较，并复用原有的模型比较引擎。Aster Works 和模型 A、B、C 均为虚构教学示例。[开源架构图](README.md#how-it-works)

本工具集可独立运行。[睿博研究（Pantheon Research）](https://pantheon-research.com/)的核心投研引擎、专有模型、评分规则、生产数据管道及商业平台仍为闭源。本项目不复现其评级、投资决策或预测。[了解产品](https://github.com/0xjacobzhao-byte/pantheon-research-overview)

## 参与贡献

欢迎提交财务数字和引文匹配的边界案例、允许再分发的样本、模型适配器或报告展示改进。请附上针对性测试并说明适用范围。完成安装后，运行 `python -m pip install pytest` 和 `python -m pytest -q tests`。请勿提交私有材料、密钥或受授权限制的数据。

如果这里的检查帮你避免了一次错误，欢迎点一颗星，让更多人找到这个项目。

[Apache-2.0](LICENSE) · 创始人 [Jacob Zhao](https://github.com/0xjacobzhao-byte) · 仅供研究与教学使用。
