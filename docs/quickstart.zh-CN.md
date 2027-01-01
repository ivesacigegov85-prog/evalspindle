# 五分钟上手

第一次使用，建议先验证「一条会通过的测试」和「一次能被定位的退化」。下面的任务都使用合成数据，不需要 API Key。安装依赖和首次构建镜像需要联网，下载时间取决于网络环境。

[English](quickstart.md) · [中文首页](../README.zh-CN.md) · [实际验证记录](verification.md)

使用本地交付的 ZIP 时，先完整解压，再双击根目录的 `START-HERE.html`。十份实测报告均可离线打开，浏览时不需要 Python、Docker 或密钥。Git 仓库只包含生成工具和示例定义。可以执行下文的命令生成自己的报告。

## 1. 选一种启动方式

**直接体验网页。** 在装有 Docker Compose 的环境中打开仓库根目录，启动 Linux 容器。

```sh
docker compose up --build -d
docker compose ps
```

等待状态为 `healthy`，打开[本机工作台](http://127.0.0.1:8765)。点击右上角语言按钮切换到中文。首次启动会在空数据库中运行十组本地示例，耗时数据来自本机。可直接跳到第 4 步。使用 `docker compose down` 停止服务并保留历史。请勿在需要保留数据的工作区加上 `--volumes`。

**在 Windows PowerShell 体验命令行。** 安装 Python 3.11 或更新版本，进入包含 `pyproject.toml` 的项目根目录。以下示例使用独立环境，无需更改系统脚本执行策略。

```powershell
python -m venv .venv-eval
.\.venv-eval\Scripts\python.exe -m pip install .
$evalcli = ".\.venv-eval\Scripts\evalspindle.exe"
& $evalcli --version
& $evalcli run starter --min-success 1 -o artifacts/first
```

如果使用 Python 启动器，可将第一行的 `python` 换成已安装的版本，例如 `py -3.12`。打开 `artifacts/first/report.html`。Reference 应通过全部 10 个任务。本地示例的 API 费用为 0，未报告的 Token 用量显示为不可用。

**在 macOS 或 Linux 体验命令行。** 在 bash 或 zsh 中运行以下命令。

```sh
python3 -m venv .venv-eval
source .venv-eval/bin/activate
python -m pip install .
evalspindle run starter --min-success 1 -o artifacts/first
```

下文使用 PowerShell。在已激活虚拟环境的 bash 或 zsh 中，把 `& $evalcli` 换成 `evalspindle`，把 `.\.venv-eval\Scripts\python.exe` 换成 `python`。查看退出码用 `echo $?`。读取运行 ID 时可直接打开 JSON 文件，复制顶层的 `id`，替换回放命令中的 `$run.id`。命令行默认使用本地数据库，Compose 默认使用容器卷，两边不会自动同步。

Intel Mac 可按上面的步骤安装核心包，或按[部署说明](deployment.md)安装工作台。可选的 OpenAI Agents SDK 有一项依赖已停止支持 Intel Mac。直接使用 OpenAI Responses 等 HTTP 适配器无需安装该 SDK。

## 2. 看懂一次退化

RC2 扩展离线包还提供 `CURRENT.html` 和 `artifacts/rc2-reports`，收录另外四组本地模型实测。查看[第 5 个事件的差异](local-models.md#one-extra-field-changed-the-result)时，注意候选输出中多出的 `turn` 字段。平台将其当作普通结果，没有调用工具。可执行 `& $evalcli review artifacts/rc2-reports --check` 复核这 38 次试验。

先执行 `& $evalcli doctor` 检查本地环境。核心命令不需要网页服务或厂商密钥。使用完整工作台时可以加上 `--studio`，它也会检查网页依赖和编译后的静态文件。

```powershell
& $evalcli run extraction --quiet -o artifacts/base
& $evalcli run extraction -a quick --baseline artifacts/base/report.json --max-drop 0 -o artifacts/new
$LASTEXITCODE
```

第二次运行会返回退出码 **1**。Quick 没有按规则合并大小写不同的标签，因此 `tag-scan` 从通过变成失败。打开 `artifacts/new/report.html` 查看对比和未通过的断言。失败时仍会生成报告。退出码 2 通常表示配置、输入或运行条件有误。

```powershell
$run = Get-Content -Raw -Encoding UTF8 artifacts/new/report.json | ConvertFrom-Json
& $evalcli replay $run.id tag-scan --agent quick --trial 1
& $evalcli export artifacts/new/report.json -o artifacts/restored
.\.venv-eval\Scripts\python.exe scripts/check_report.py artifacts/new --baseline artifacts/base/report.json
```

回放只读已记录的事件。重新导出使用旧记录。最后一条命令按原始基线重算对比、评分和门禁，再逐字节检查六种报告。若显示 `Recorded quality gate failed` 并返回 0，说明它成功复核了原来的失败结论。再次执行 `run` 会产生新的运行 ID 和耗时。

把两份报告放到一个可离线浏览的[目录页](reports.md)里。以下命令仅创建新文件，再次生成时请换一个文件名。

```powershell
.\.venv-eval\Scripts\python.exe marketplace/templates/gallery.py --lang zh -o artifacts/library.html artifacts/base artifacts/new
```

打开 `artifacts/library.html`。每张卡片都可以查看原始报告，或下载另外五种格式。移动文件时请保留目录页与两个报告文件夹的相对位置。

也可以直接使用安装包提供的命令复核原始文件，并对同一份证据应用新的发布条件。

```powershell
& $evalcli verify artifacts/new --baseline artifacts/base/report.json
& $evalcli analyze artifacts/base/report.json artifacts/new/report.json --max-drop 0
```

第一条命令应成功，因为六种文件可以复现原始判定。第二条会显示 **BLOCK**，表示候选版本存在退化。需要阻止构建时加上 `--enforce`。如需复查具体差异，参见[一分钟演示和中文说明](walkthrough.md)。

## 3. 用一次修改检查改进

```powershell
& $evalcli run -c examples/prompts.yaml -o artifacts/prompts
```

查看 `artifacts/prompts/report.html`。同一份标签输入重复三次。原提示要求保留大小写，修改后的提示要求归一化。Quick 对这两种指令有确定性的处理逻辑，预期分别通过 0/3 和 3/3。真实模型的结果需要单独实测。

## 4. 在网页中复查

1. 打开「测试套件」，选择 Core 36。发起运行时先选择 Reference 再选 Quick，重复次数设为 2。共 144 个试次。
2. 打开「对比分析」，选择同一份记录中的两个 Agent，确认基线是 Reference，将结果筛选到退化项。点击对应的轨迹入口。
3. 查看 `tag-scan` 第一次失败的输入、可见回答、断言和耗时。回放不会再次调用模型或工具。
4. 在「报告」导出 JSON 作为可复查的证据。向他人发送前检查输入、提示词、模拟文件及可见输出是否适合分享。

若从 Git 源码直接安装，默认只含 Python 核心。需要网页时参考[构建说明](deployment.md)。随本地交付包提供的 wheel 已打包网页资源，可在交付包根目录执行以下命令，无需安装 Node。

```powershell
.\.venv-eval\Scripts\python.exe -m pip install "./dist/evalspindle-1.0.0rc2-py3-none-any.whl[web]" --force-reinstall
& $evalcli studio --demo
```

请先停止占用 8765 端口的其他实例，或为 `studio` 指定 `--port 8766`。演示记录仅在空数据库中生成。

### 在工作台中打开已有报告

解压本地交付包，按上面的说明安装带 `[web]` 的 wheel。若只想查看实测报告，关闭其他工作台实例，在交付包根目录执行以下命令。

```powershell
.\.venv-eval\Scripts\python.exe scripts\review_reports.py artifacts\sample-reports
```

打开[本机工作台](http://127.0.0.1:8765)，进入「对比分析」。左侧选择编号以 `323da3af` 开头的记录，右侧选择以 `fe7f2b9b` 开头的记录，两侧都选 `direct`。展开「配置变化」，再点下方任务行的轨迹图标查看工具何时停止调用。

![从两份实测报告比较相同模型、任务和提示词的表现](images/review-zh.png)

查看模式严格核对完整的六种导出文件和原始基线，使用临时内存库，不会启动网络模型，也不会改写原报告。可以在本次会话运行新的本地示例，退出前请导出需要保留的新结果。详情见[报告说明](reports.md)。

## 5. 换成自己的用例

要从可编辑的 Python 智能体开始，在仓库根目录执行 `& $evalcli init agent-check`。该命令只创建新目录，同名目录已存在时会停止。进入新目录后按照其中的 README 修改智能体边界条件并升级版本，保留测试预期不变。详细命令见[中文首页](../README.zh-CN.md)。

复制 [total.yaml](../examples/total.yaml)，只修改一个批次数量，保留原来的预期总数。运行修改后的文件，确认测试先失败，独立核算新总数后再更新预期。更多规则见[用例指南](authoring.md)。[Python 接入](adapters.md)与命令行插件都属于可信代码，只运行已审查的实现。

网络模型需先执行 `--quote` 查看目标、价格日期和预算。确认可接受后才能使用对应的授权码。模型裁判的主观意见与客观断言分栏保存。参考[本地两模型实验](local-models.md)与[费用说明](pricing.md)。仓库还提供 [GitHub Actions 工作流](ci.md)。启用后续提交检查前，请先核对仓库的托管额度。
