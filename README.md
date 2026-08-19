# EchoGraph 回声增长图谱

把零散的微博公开信号、本人内容反馈和指标观察，编译成一条可追溯的运营决策链：**弱信号 → 用户需求/叙事缺口 → 一个可证伪内容实验 → 人工决策 → 结果回执 → 学习卡**。

![EchoGraph 学习卡界面](docs/assets/echograph-learning-card.png)

## 它解决什么问题

普通社媒监听告诉你“大家在说什么”，但运营人员真正缺的是下一步：这个讨论是不是正在形成、为什么值得行动、应该测试什么、什么结果算失败、测试后继续还是停止。

EchoGraph 的利基是 **小团队的证据型内容决策**：

- 用可比时间窗、独立作者和不同内容指纹识别正在形成的信号，避免把单次热闹误判为趋势；
- 把评论中的“没看懂、缺证据、不适合我、怎么用”聚成匿名需求和叙事缺口；
- 每轮最多提出一个实验候选，并要求运营人员补齐基线、成功指标、观察窗和停止条件；
- 把实验、回读证据和结论绑回同一张关系图，输出 `CONTINUE / REFRAME / RETEST / STOP`；
- 默认只读，不自动发布、不找私人联系方式、不做个人潜客评分、不做政治监控。

它不是通用舆情大屏、自动写作器、自动外呼工具或增长归因系统。

## 谁适合使用

- 没有专职产品经理和数据分析师的微博创作者；
- 需要从评论区持续发现选题和产品表达问题的小团队；
- 希望验证“为什么发、验证什么、结果如何”而不只追热点的运营人员；
- 需要保留证据、人工审批和复盘边界的非商业研究与教学团队。

## 在哪里下载

- 公开仓库：<https://github.com/ravenPanda/weibo-echo-graph>
- 安装包：<https://github.com/ravenPanda/weibo-echo-graph/releases/tag/v1.0.0>
- 直接下载：<https://github.com/ravenPanda/weibo-echo-graph/releases/download/v1.0.0/weibo-echo-graph-1.0.0.zip>

下载后先用同目录的 `.sha256` 文件核对安装包，再安装。

## 运行要求

- Windows：PowerShell 7；
- Python 3.10 或更高版本；核心脚本仅使用 Python 标准库；
- 合成验证不需要微博账号、网络或微博 CLI；
- 真实运营验证需要用户自行取得并授权微博官方 weibo-cli。本仓库不捆绑、不下载、也不代替官方 CLI。

## 三步安装

### 1. 下载并校验

```powershell
$zip = '.\weibo-echo-graph-1.0.0.zip'
$expected = (Get-Content "$zip.sha256" -Raw).Split(' ', [System.StringSplitOptions]::RemoveEmptyEntries)[0].ToLowerInvariant()
$actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $zip).Hash.ToLowerInvariant()
if ($actual -ne $expected) { throw '安装包 SHA-256 不匹配，停止安装' }
```

### 2. 解压并预演安装

```powershell
Expand-Archive -LiteralPath .\weibo-echo-graph-1.0.0.zip -DestinationPath .\echograph-release
Set-Location .\echograph-release\weibo-echo-graph
pwsh -NoProfile -File .\install.ps1 -TargetPlatform Codex -WhatIf
```

预演只显示目标，不写入文件。

### 3. 安装到 Codex

```powershell
pwsh -NoProfile -File .\install.ps1 -TargetPlatform Codex
```

安装器默认拒绝覆盖已有目录、符号链接/Junction/reparse 路径和清单哈希不一致。其他支持 Agent Skill 目录约定的宿主，请使用：

```powershell
pwsh -NoProfile -File .\install.ps1 -TargetPlatform Custom -DestinationRoot 'C:\path\to\your\skills'
```

本发行版只在 Codex 上完成实际 Skill smoke；其他宿主属于目录级兼容设计，需在对应客户端实机验证，不能视为已认证兼容。

## 10 分钟合成验证

在解压后的仓库根目录运行：

```powershell
pwsh -NoProfile -File .\verify.ps1
```

该命令会在临时目录中：

1. 运行全部离线自测；
2. 用仓库内合成样例生成 `context-graph.json`；
3. 记录一次人工批准的本地实验草稿；
4. 绑定合成回读并生成 `learning-card.json`；
5. 输出 `verification-receipt.json`。

通过标准：终端最后显示 `ECHOGRAPH_SYNTHETIC_VERIFICATION_PASS`，且回执中同时出现：

- `graph_status = READY_FOR_HUMAN_REVIEW`
- `experiment_status = HUMAN_APPROVED_LOCAL_DRAFT`
- `learning_status = LOCAL_LEARNING_CARD`
- `publication_authorized = false`
- `platform_write_operations = 0`

这只证明发行包完整、脚本可运行、合成闭环可复现；不证明真实趋势命中率、增长效果或因果关系。

## 运营人员如何做真实验证

完整步骤、验收表和停止条件见 [《运营人员验证与下载说明》](OPERATOR_VALIDATION_GUIDE.md)。最小真实验证必须满足：

- 先由官方 CLI 完成 `Preflight` 和 `Inventory`；
- 使用至少两个不重叠且时长可比的窗口；
- 只执行经批准、带额度和失效时间的 GET；
- 公开作者只做不可逆别名化，不保存联系方式；
- 运营人员人工审阅证据、补齐实验字段并决定是否测试；
- 任何发布、评论、回复、转发、点赞、关注或删除都需要新的精确单次授权；
- 发布后只在约定观察窗结束时回读，不能把相关性写成因果。

## 目录

```text
skills/weibo-echo-graph/       可安装 Skill
docs/assets/                   产品界面图
install.ps1                    安全安装器
verify.ps1                     一键合成验证
OPERATOR_VALIDATION_GUIDE.md   完整运营验证说明
VALIDATION_REPORT.md           公开发行验证与证据缺口
MANIFEST.json                  文件大小与 SHA-256 清单
checksums.sha256               公开校验表
LICENSE.md                     PolyForm Noncommercial 1.0.0
LICENSE_SCOPE.md               许可范围与排除项
SECURITY.md                    安全边界与报告方式
PRIVACY.md                     数据与隐私说明
```

## 状态边界

- `PASS`：仅指本地发行包和已列明合成测试通过；
- `READY_FOR_HUMAN_REVIEW`：可以交给运营人员审阅，不代表可以发布；
- `HUMAN_APPROVED_LOCAL_DRAFT`：人工完成本地实验卡，仍不授权平台写操作；
- `LOCAL_LEARNING_CARD`：本地结果复盘完成，不代表因果增长；
- GitHub 公开不等于微博官方认证、比赛入选或商业可用。

## 许可

原创代码、Skill、安装/校验工具采用 [PolyForm Noncommercial 1.0.0](LICENSE.md)。原创说明文档和合成样例采用 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)。商业使用、代运营交付或付费产品集成需另行取得授权。详见 [LICENSE_SCOPE.md](LICENSE_SCOPE.md)。
