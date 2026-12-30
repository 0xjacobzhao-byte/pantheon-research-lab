<div align="center">
  <img src="frontend/public/pantheon.webp" width="64" alt="Pantheon Research" />
  <h1>Pantheon Research Lab</h1>
  <strong>找出 AI 研究中的财务错误</strong>
  <p>对照原文核对数字 · 重新计算比率 · 发现被改动的引文</p>
</div>

[English](README.md) · **[核对研究文本](https://0xjacobzhao-byte.github.io/pantheon-research-lab/)** · **[试用 False Alpha](https://0xjacobzhao-byte.github.io/pantheon-research-lab/false-alpha/)** · [Python 与命令行](#python-工具) · [评测案例](#评测案例) · [Skills](#skills) · [核验说明（英文）](docs/verification.md) · [参与贡献](#参与贡献)

**[Pantheon 公开研究](https://github.com/0xjacobzhao-byte/pantheon-research-overview/blob/main/docs/research/README.md)** · [全部 30 篇英文文章](https://github.com/0xjacobzhao-byte/pantheon-research-overview/blob/main/docs/research/README.md#the-notes) · [如何核验 AI 研报](https://github.com/0xjacobzhao-byte/pantheon-research-overview/blob/main/docs/research/how-to-verify-ai-financial-research.md) · [为什么回测可能靠运气胜出](https://github.com/0xjacobzhao-byte/pantheon-research-overview/blob/main/docs/research/winning-strategy-no-alpha.md)

<picture>
  <source media="(max-width: 560px)" srcset="assets/playground-mobile.png" />
  <img src="assets/playground.png" alt="演示页对照原文与研究文本。研究写营收增长 21.3%，原文为 12.3%，该数字被标为不符，其余三个数字一致。" />
</picture>

提供一份原文，以及根据原文写成的文字。工具会列出哪些数字一致、哪些不符，以及哪些内容它无法核对。规则全部是普通的 Python 代码，不调用模型，无需账户或 API 密钥，文本只留在你的电脑上。

## 演示页

[在浏览器中打开](https://0xjacobzhao-byte.github.io/pantheon-research-lab/)。页面提供十一个示例，也可以粘贴自己的文字。它在页面内运行同一套 Python 代码，不会把你输入的内容发送到任何地方。界面为英文，可核对简体中文正文。

如需在自己的电脑上运行，请安装 Node.js 20 或更高版本：

```sh
git clone https://github.com/0xjacobzhao-byte/pantheon-research-lab.git
cd pantheon-research-lab/frontend
npm ci
npm run playground
```

然后打开 [localhost:5174](http://localhost:5174)。[运行原理与自行部署（英文）](docs/playground.md)

## False Alpha

核对工具检查研究文本是否与原文一致。[False Alpha](https://0xjacobzhao-byte.github.io/pantheon-research-lab/false-alpha/) 检查另一类说法：一个回测出色的策略是真的有效，还是只因为试得够多？

<a href="https://0xjacobzhao-byte.github.io/pantheon-research-lab/false-alpha/"><picture>
  <source media="(max-width: 560px)" srcset="assets/false-alpha-mobile.png" />
  <img src="assets/false-alpha.png" alt="False Alpha 页面。模拟市场中没有任何可发现的规律，测试 1,000 条规则后，胜出者的回测信息比率为 1.12，真实值为 −0.04。四种检验中有两种误判为有效。" />
</picture></a>

在一个没有任何规律的模拟市场中搜索策略，可以随机尝试，也可以不断从表现最好的规则中学习。随后比较四种检验方法，再看当微弱的真实优势存在时，它们会漏掉多少。数据全部为模拟，计算在浏览器内完成，界面为英文。

同一实验也可用一个简短的 Python 文件运行，需要 numpy：

```sh
python -m pip install numpy
python examples/false_alpha.py
```

[方法、局限与复现方式（英文）](docs/false-alpha.md) · [完整研究（英文）](https://github.com/0xjacobzhao-byte/pantheon-research-overview/blob/main/docs/research/winning-strategy-no-alpha.md)

## Python 工具

```sh
git clone https://github.com/0xjacobzhao-byte/pantheon-research-lab.git
cd pantheon-research-lab
python -m venv .venv
source .venv/bin/activate
python -m pip install .
```

需要 Python 3.11 或更高版本。Windows 请用 `.venv\Scripts\activate` 激活环境。本项目未发布到 PyPI。

**命令行**

```sh
echo "青禾科技2025年营业收入为34.2亿元，同比增长12.3%。" > source.txt
echo "青禾科技2025年营业收入为342亿元，同比增长12.3%。" > report.txt
pantheon verify --source source.txt --report report.txt
```

```text
DIFFERS        revenue (2025): 342亿元
               source: 34.2亿元
               The claim is 10 times too large. Check the scale.
               note: Both sides write 元, so the currency itself was not checked.
MATCH          revenue change (2025): 12.3%
               source: 12.3%
               The figures agree.

2 figure(s): 1 matched, 1 discrepant, 0 unresolved. 0 passage(s) not checked.
Both texts were read as being about 青禾科技.
Checked against the supplied source only. The source itself was not verified.
```

加上 `--json` 可输出完整结果。退出码 0 表示全部一致，1 表示存在不符，2 表示输入无法读取，3 表示仍有内容需要人工判断。

**Python**

```python
from pantheon_lab import verify

result = verify(source_text, model_answer)
print(result["outcome"])  # matched、discrepancy、unresolved 或 empty
for finding in result["findings"]:
    print(finding["status"], finding["claim"]["text"], finding["reason"])
print(result["unchecked"])  # 没有规则能核对的文字
```

在模型调用前后如何使用，见 [check_model_answer.py](examples/check_model_answer.py)。

### 能做什么，不能做什么

| 可以核对 | 需要你来判断 |
| --- | --- |
| 金额、比率和每股数据，包括币种、数量级、正负号和报告期 | 原文本身是否正确 |
| 百分比与百分点的区别 | 因果、预测、建议和语气 |
| 20 种常用计算，如利润率、自由现金流和市盈率 | 图表、复杂表格和少见的表述 |
| 原文中报告期、币种和数量级明确的简单 Markdown 表格的金额数据 | 待核对报告中的表格，或表头含义不明确的表格 |
| 引文是否逐字一致 | 引文能证明什么 |

工具用固定规则阅读英文和简体中文正文，因此经常会选择不下结论。在最近一次盲测中，较早的版本确认了 84 份正确文本中的 34 份，查出 89 份错误文本中的 37 份，其余交由人工判断。现在的规则更严格，留给人工的更多。[测试说明（英文）](docs/verification.md#how-it-was-tested)

“一致”只表示措辞和数字与你提供的原文相符，不代表整份研究正确。[AI 金融研究可信吗？（英文）](https://github.com/0xjacobzhao-byte/pantheon-research-overview/blob/main/docs/research/how-to-verify-ai-financial-research.md)用一份有错误的回答逐条说明。

## 评测案例

[110 个短案例](evaluation/README.md)用来检验一个系统能否判断原文是否支持某条财务表述，涵盖报告期、会计勾稽、证据缺失、数字资产等十个方面。每个案例都有答案和解释，公司均为虚构。可用于任何模型或工具：

```sh
pantheon benchmark --answers my-answers.jsonl
pantheon benchmark --sample
```

第一版是公开的开发集，不是保密测试，也不用于排名。本项目自己的核对程序只回答了 110 个案例中的 13 个，全部正确。其余 97 个需要判断力，或超出现有规则能识别的表述，因此留给人工判断。[完整结果与评分方法（英文）](evaluation/README.md)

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

## 示例

| 示例 | 内容 |
| --- | --- |
| [核对模型回答](examples/check_model_answer.py) | 数字与原文不符时退回草稿 |
| [False Alpha](examples/false_alpha.py) | 在没有规律的市场中搜索策略，看哪些检验会误判 |
| [比较多份回答](examples/research_audit.py) | 核对多个模型的数字和引文，可用 `--file` 导入自己的数据 |
| [证据完整性](examples/verify_evidence.py) | 计算证据摘要，发现缺失或过时的材料 |
| [引文定位](examples/verify_citations.py) | 定位一段引文并还原原文字符 |
| [财务数字核对](examples/verify_financial_claims.py) | 使用随 Skill 附带的 `audit_claims` |
| [多模型比较](examples/compare_models.py) | 比较判断、置信度和证据缺口 |

数据格式见[多份回答的比较（英文）](docs/response-audits.md)。早期的网页工作区可用 `docker compose up --build` 启动，地址为 [localhost:5173](http://localhost:5173)。

演示页、Python 包和命令行使用同一份代码。浏览器测试会重跑全部 110 个案例，结果必须与 Python 完全相同。[架构图](README.md#how-it-works)

本工具集独立于[睿博研究（Pantheon Research）](https://pantheon-research.com/)平台。平台的模型、评分规则和数据管道仍为闭源，本项目不复现其评级、投资决策或预测。[了解产品](https://github.com/0xjacobzhao-byte/pantheon-research-overview)

## 参与贡献

欢迎提交新的评测案例、核对程序读错的表述，或更清楚的说明。请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)（英文）。

如果这里的检查帮你避免了一次错误，欢迎点一颗星，让更多人找到这个项目。

[Apache-2.0](LICENSE) · 创始人 [Jacob Zhao](https://github.com/0xjacobzhao-byte) · 仅供研究与教学使用，不构成投资建议。
