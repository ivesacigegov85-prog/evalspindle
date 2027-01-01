import { ArrowRight, BookOpen, GitCompareArrows, ShieldCheck, Terminal, Workflow } from 'lucide-react'
import { navigate, useStudio } from './lib'
import { Button, Code } from './ui'
import './welcome.css'

export function Welcome() {
  const { t, newRun, openDocs } = useStudio()
  return (
    <div className="welcome">
      <section className="panel welcome-main">
        <div className="welcome-intro">
          <span>
            <ShieldCheck size={16} />
            {t('Local examples · No API key', '本地示例 · 无需 API 密钥')}
          </span>
          <h2>{t('See a regression from start to finish', '从一次真实运行找到退化原因')}</h2>
          <p>
            {t(
              'Give two local agents the same three extraction tasks. One leaves duplicate tags in its answer. You can inspect the exact check that catches it.',
              '让两个本地智能体执行相同的三项提取任务。其中一个会留下重复标签，你可以查看发现这处错误的具体断言。',
            )}
          </p>
          <div className="welcome-actions">
            <Button
              kind="primary"
              icon={GitCompareArrows}
              onClick={() =>
                newRun({
                  suite: 'extraction@1',
                  agents: ['reference@1', 'quick@1'],
                  label: t('First comparison', '首次对比'),
                })
              }
            >
              {t('Compare local agents', '对比本地智能体')}
            </Button>
            <Button onClick={() => newRun({ suite: 'starter@1', agent: 'reference@1' })}>
              {t('Try Starter 10', '尝试入门 10 项')}
            </Button>
          </div>
        </div>
        <ol className="welcome-steps">
          {[
            [
              t('Review the setup', '检查运行配置'),
              t('Reference and Quick use synthetic inputs.', 'Reference 与 Quick 只使用合成数据。'),
            ],
            [
              t('Open Compare', '打开对比分析'),
              t('After the run, filter to regressions.', '运行完成后，筛选发生退化的任务。'),
            ],
            [
              t('Replay the trace', '回放执行轨迹'),
              t('Inspect tag-scan without running it again.', '无需重新执行即可查看 tag-scan。'),
            ],
          ].map(([title, body], index) => (
            <li key={title}>
              <span>{index + 1}</span>
              <div>
                <b>{title}</b>
                <p>{body}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>
      <section className="panel welcome-card">
        <Workflow size={22} />
        <h2>{t('Design a test', '设计一项测试')}</h2>
        <p>
          {t(
            'Define an input, expected result, allowed tools and limits. Start with the form or import a YAML or JSON file.',
            '定义输入、预期结果、可用工具和限额。可使用表单，也可导入 YAML 或 JSON。',
          )}
        </p>
        <Button icon={ArrowRight} onClick={() => navigate('suites')}>
          {t('Open test suites', '打开测试套件')}
        </Button>
      </section>
      <section className="panel welcome-card">
        <Terminal size={22} />
        <h2>{t('Bring your own agent', '接入自己的智能体')}</h2>
        <p>
          {t(
            'Run this in a terminal with EvalSpindle installed. Edit the generated Python handler and the three checks.',
            '在已安装 EvalSpindle 的终端中运行。可编辑生成的 Python 函数及三项检查。',
          )}
        </p>
        <Code value="evalspindle init agent-check" copy />
      </section>
      <Button kind="subtle" icon={BookOpen} onClick={openDocs}>
        {t('Read the quick guide', '阅读快速指南')}
      </Button>
    </div>
  )
}
