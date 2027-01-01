# EvalSpindle

**像测试软件一样测试智能体。** 用同一份任务比较 Agent、模型和提示词，用可检查的结果决定是否发布。

[English](README.en.md) · [项目首页](README.md) · [五分钟上手](docs/quickstart.zh-CN.md) · [技术文档](docs/README.md) · [验收指南](docs/acceptance.zh-CN.md) · [验证记录](docs/verification.md) · [项目调研](COMPETITOR_ANALYSIS.md)

**1.0.0rc3 发布候选版** · Python 3.11+ · MIT · 默认本地运行 · [下载安装包](https://github.com/ivesacigegov85-prog/evalspindle/releases)

内置 36 项原创合成任务，首次体验无需 API Key。Python 引擎、CLI 和可选的中英文工作台共用相同的任务、评分和报告格式。

[一分钟演示](docs/walkthrough.md) · [发布决策与费用测算](docs/analysis.md) · [团队试用指南](docs/pilot.md)

![工作台中文深色界面，数据来自本地示例运行](docs/images/dashboard-zh-dark.png)

## 先跑一次

可从终端获取项目。已有源码时直接进入项目目录。

```sh
git clone https://github.com/ivesacigegov85-prog/evalspindle.git
cd evalspindle
```

在源码根目录使用 Python 3.11 或更新版本，推荐在独立虚拟环境里安装。

```sh
python -m pip install .
evalspindle run starter -o artifacts/first
evalspindle run -c examples/prompts.yaml -o artifacts/prompts
```

第一条测试运行 10 项本地任务。第二条用两版提示词重复提取标签。示例程序对大小写的处理不同，预期一个版本失败、另一个版本通过。打开 `artifacts/prompts/report.html` 查看断言、对比和时间线。示例通过率只衡量示例程序在这些任务中的行为。

如果拿到带安装包和报告的本地 ZIP，完整解压后打开 `START-HERE.html` 可直接浏览十份离线报告。安装网页依赖后，还可以把它们[载入临时工作台](docs/quickstart.zh-CN.md#在工作台中打开已有报告)，交互比较和回放。在仓库中，可用[社区模板](marketplace/templates/gallery.py)把自己的多组结果整理成同样的中英文[报告目录](docs/reports.md)。

## 用自己的 Agent 验证一次修复

```sh
evalspindle doctor
evalspindle init agent-check
cd agent-check
evalspindle run -c plan.yaml -o artifacts/before
```

首次预期通过 2/3，退出码为 1。在 `alert_agent.py` 中把 `>` 改为 `>=`，把 `plan.yaml` 的 `revision` 设为 `'2'`，原样保留测试定义。

```sh
evalspindle run -c plan.yaml --baseline artifacts/before/report.json -o artifacts/after
evalspindle verify artifacts/after --baseline artifacts/before/report.json
evalspindle analyze artifacts/before/report.json artifacts/after/report.json
cd ..
```

修复后应为 3/3，通过率提高 33.33 个百分点。Python Agent 未提供用量，费用保持不可用。工作台的「对比分析」可以查看每项退化的首个可见差异，也能按业务量和费用上限导出决策摘要。

## 定位偶发失败

```sh
python -m examples.repeats
evalspindle stability artifacts/repeats/report.json --enforce
```

示例会在第 2 次故意漏算一批，实际得到 31，正确值为 42。4 次中有 3 次通过，第二条命令应返回退出码 1。用示例打印的回放命令，或在工作台打开该次运行的「重复运行诊断」，直接查看首次通过与首次未通过的记录。

一致率和正确率需要分开看。每次都算错也可能得到 100% 一致率，因此应同时设置 `--min-success`。只有一条记录时，一致率显示为不可用。详见[诊断规则与示例](docs/stability.md)。

[查看中文移动端截图](docs/images/stability-zh-mobile.png) · [查看真实本地模型记录的诊断表](docs/evidence/rc3-stability.md)

## 启动工作台

```sh
docker compose up --build -d
```

访问 [本机工作台](http://127.0.0.1:8765)。首次打开需要等待构建和初始化。空数据库会执行十轮真实本地测试。数据库保存在命名卷中。`docker compose down` 停止服务并保留数据。默认只发布到回环地址，网络模型调用关闭。也可以直接[从源码构建界面](docs/deployment.md)。

1. 在「基准目录」查看任务原文、预期结果和评分规则。在「测试套件」用表单或 YAML / JSON 新建自己的版本。
2. 在「运行记录」新建任务，勾选 Reference 和 Quick，选择 Core 36，重复两次。共执行 144 次，按 Agent 分开判定门槛。
3. 在「对比分析」只看退化项，选择标签提取任务，跳到首次失败的试次。回放只读取记录。「重新执行」会启动新运行。
4. 在「实验」比较提示词版本。在运行详情输入最低通过率和单次平均费用上限。用「报告」导出 HTML、Markdown、JSON、CSV、JUnit XML 或 GitHub Actions 摘要。

## 接入与费用

| 接入方式 | 示例 |
| --- | --- |
| Python Agent | `evalspindle run -c examples/python.yaml` |
| 可信本地进程 | `evalspindle run -c examples/command.yaml` |
| 自定义适配器、工具和评分器 | [社区目录](marketplace/README.md) |
| 两款真实模型的离线对照 | [复现实验与原始统计](docs/local-models.md) |
| Ollama 和本地兼容接口 | `evalspindle run -c examples/ollama.yaml --quote` |
| OpenAI、OpenAI Agents SDK、Anthropic、Gemini | `evalspindle run -c examples/providers.yaml --quote` |

模型接口需要先查看价格来源、日期、端点和上限，然后明确授权。不要将真实密钥写入任务、提示词、Git 或命令行。未报告的数据以空值或横线表示。预算依据调用前估算与服务商返回的用量，不能保证最终账单金额。示例进程和插件是可信代码，拥有操作系统授予的权限。模拟文件、订单、日程和草稿只存在于试次的临时环境中。

## 一次真实模型对比

在同一台本地 CPU 上，Qwen2.5 0.5B 和 SmolLM2 360M 分别执行三个合成任务，每项重复两次。Qwen 通过 2/6，SmolLM2 通过 0/6。两组重复结果都完全一致，其中也包括重复出现的错误。这个样本只用于演示诊断流程，无法给模型做综合排名。

打开[用量和任务明细](docs/images/local-models-zh.png)，再看[失败轨迹](docs/images/local-error-zh.png)。SmolLM2 提供的工具参数格式错误，工具没有执行，模型已报告的 Token 仍被计入。该试次的加权得分为 66.5%，执行状态为错误。决定能否通过的是客观断言和执行限制。

## 如何复查一次变更

```sh
evalspindle run core --quiet -o artifacts/base
evalspindle run core -a quick --baseline artifacts/base/report.json --max-drop 0 -o artifacts/candidate
```

第二条指令演示阻断一次退化，预期退出码为 1。只有任务 ID 和规范化定义指纹都一致时才计入配对。改变任务定义后会单独列出。JSON 归档可以重新导出，重新执行时的延迟和模型回答可能变化。模型裁判是可选的主观意见，不改变客观通过判定。

在一次[本地模型对照实验](docs/local-models.md#two-turn-tool-use-with-llamacpp)中，Qwen2.5 1.5B 拿到正确数据后仍会重复调用工具。引擎改为在用完额度后隐藏工具，并提示模型给出最终答案。相同模型、任务、三版提示词和评分规则下，通过数从 0/12 变为 12/12。两组都严格执行一次工具调用上限。结果只适用于这两道合成任务，详见[逐次记录](docs/evidence/llama-cpp.json)。

技术细节见[架构](ARCHITECTURE.md)、[计费](docs/pricing.md)、[编写任务](docs/authoring.md)、[CI](docs/ci.md) 与[安全边界](SECURITY.md)。欢迎提交带验证方法的[贡献](CONTRIBUTING.md)。
