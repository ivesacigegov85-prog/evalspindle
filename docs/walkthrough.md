# A regression in one minute

[Open or download the 60-second walkthrough](images/walkthrough.mp4) · [Read the decision from this run](evidence/walkthrough.md) · [Start Studio](deployment.md)

This silent video shows ten captioned views captured from one local Studio session. Each view lasts six seconds. Time between actions is omitted. It is a guide to the interface, not a speed measurement. To start on an empty database with demo seeding disabled, use `evalspindle --db tour.sqlite3 studio` after installing the web extra and browser assets. Choose a fresh path.

## Transcript · 中英对照

| Time | Action and observation | 操作与观察 |
| --- | --- | --- |
| 00:00 | Start from an empty workspace. Choose **New run**. | 从空工作区选择“新建运行”，无需 API 密钥。 |
| 00:06 | Choose Core 36, Reference and Quick. Two repeats produce 144 trials. | 选择 Core 36 和两个本地智能体，各重复两次，共 144 次试验。 |
| 00:12 | The combined 93.1% hides Quick's failure to meet 90%. Read the individual rows. | 总成功率为 93.1%，但 Quick 未达到单个智能体 90% 的门槛。 |
| 00:18 | Open **Compare**. All 36 tasks match. Quick loses 13.89 percentage points. | 进入对比页，36 个任务全部匹配。Quick 的成功率下降了 13.89 个百分点。 |
| 00:24 | Set 2,500 trials per month and a USD 0 API cap. Both local programs fit. | 将每月试次数设为 2,500，API 费用上限设为 0 美元。两个本地程序均符合要求。 |
| 00:30 | Select **Regressions**. Five tasks remain. Find **Extract unique issue tags**. | 只看退化项，在 5 个任务中找到提取唯一标签的任务。 |
| 00:36 | Open **First difference**. Quick retains duplicates with different capitalization. | 查看首个可见差异。Quick 保留了大小写不同的重复标签。 |
| 00:42 | Open the candidate trace. The result satisfies the JSON schema but fails equality. | 打开候选轨迹。JSON 结构符合要求，实际内容与参考答案不同。 |
| 00:48 | Restart replay and step to the input. No new execution occurs. | 从头回放并前进到用户输入，期间没有发起新执行。 |
| 00:54 | Return to Compare. Download the Markdown brief without the underlying messages. | 返回对比页，下载不包含原始对话的 Markdown 决策摘要。 |

![First visible difference on the tag extraction task](images/difference.png)

The reference passed 72 of 72 trials. Quick passed 62 of 72. Both repeated their outcomes consistently. The deterministic programs deliberately differ, so this exercise says nothing about commercial model quality. The USD 0 figure covers API charges only. Hardware, electricity and staff time are outside that figure.

See [paired analysis](analysis.md) for the calculation and its limits. To reproduce the smaller three-task example first, select **Compare local agents** on the empty screen. Its six trials do not qualify for the task-mix interval.

视频使用一次真实本地运行的十个界面截图，每幅停留六秒，省略了操作间隔。它展示的是工作流程。耗时请以实际报告为准。这里的程序是刻意设计的对照示例，不能据此判断真实模型排名。更多操作见[中文快速开始](quickstart.zh-CN.md)。
