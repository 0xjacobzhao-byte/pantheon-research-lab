<div align="center">
  <img src="frontend/public/pantheon.webp" width="64" alt="Pantheon Research" />
  <h1>Pantheon Research Lab</h1>
  <strong>面向可信金融 AI 的开源工具集</strong>
  <p>核对财务数据 · 追溯引文出处 · 比较模型判断</p>
</div>

[English](README.md) · [快速上手](#快速上手) · [Python API](#python-api) · [示例](#示例) · [核验方法与限制](docs/verification.md) · [参与贡献](#参与贡献)

**引文一字不差，分析中的数字仍可能出错。** 安装后运行 `python examples/research_audit.py`，即可核对三份模拟回答引用的同一段财报。全程在本地运行，无需 API 密钥、模型推理或数据库。

本工具集可独立运行。[睿博研究（Pantheon Research）](https://pantheon-research.com/)的核心投研引擎、专有模型、评分规则、生产数据管道及商业平台仍为闭源。本项目不复现其评级、投资决策或预测。[了解产品](https://github.com/0xjacobzhao-byte/pantheon-research-overview)

## 快速上手

使用 Python 3.11 或 3.12，在 macOS 或 Linux 终端中执行以下命令。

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

## Python API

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
report = compare_research(data["responses"], evidence=pack)
print(report["disagreement_matrix"][0]["factor"])  # business_quality
```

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

## 参与贡献

欢迎提交财务数字和引文匹配的边界案例、允许再分发的样本、模型适配器或报告展示改进。请附上针对性测试并说明适用范围。完成安装后，运行 `python -m pip install pytest` 和 `python -m pytest -q tests`。请勿提交私有材料、密钥或受授权限制的数据。

[Apache-2.0](LICENSE) · 创始人 [Jacob Zhao](https://github.com/0xjacobzhao-byte) · 仅供研究与教学使用。
