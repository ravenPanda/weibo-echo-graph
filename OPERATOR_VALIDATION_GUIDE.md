# 微博运营人员验证与下载说明：如何在 30 分钟内判断 EchoGraph 是否真有用

版本：1.0.0  
验证对象：EchoGraph 回声增长图谱（`weibo-echo-graph` Skill）  
适用人群：微博创作者、内容运营、品牌内容团队、产品运营与非商业研究团队

## 一、先说结论：它的实用价值是什么

EchoGraph 不替你“猜爆款”，也不自动发微博。它解决的是一个更靠近真实工作的问题：**运营人员每天看到热搜、竞品内容、评论区追问和账号指标，却很难把这些证据连成一个可执行、可验证、可复盘的决定。**

它把三类常见工作合并为一条管线：

1. **评论区产品经理**：从本人内容和公开讨论中归纳匿名需求，不把单个用户变成销售线索；
2. **叙事缺口雷达**：找出内容“讲了什么”和用户“没听懂、缺证据、不知道是否适合自己”之间的差距；
3. **创作者增长复盘室**：把选题假设、发布内容、回读反馈和下一步决策放进同一条证据链。

最终不是一堆摘要，而是一张关系图和一个有限实验：

```text
观察窗口 → 原始证据 → 成形信号 → 匿名需求/叙事缺口
         → 一个实验候选 → 人工补齐与批准 → 回读结果 → 学习卡
```

对运营人员最直接的价值有四个：

- **更早但不冒进**：在热度完全爆发前发现信号，同时要求新作者、新内容指纹和速率一起过门；
- **把评论变成产品输入**：将“要案例、要价格、要步骤、担心风险”等问题组织成可核查的需求簇；
- **一次只测一个假设**：避免同时改标题、内容结构、对象和发布时间，最后不知道什么有效；
- **保留停止权**：缺证据、涉隐私、窗口不可比或结果不支持时，系统会要求观察、重构或停止。

## 二、从哪里取得

公开仓库：<https://github.com/ravenPanda/weibo-echo-graph>  
v1.0.0 安装包：<https://github.com/ravenPanda/weibo-echo-graph/releases/tag/v1.0.0>  
直接下载：<https://github.com/ravenPanda/weibo-echo-graph/releases/download/v1.0.0/weibo-echo-graph-1.0.0.zip>

Release 页面应同时看到：

- `weibo-echo-graph-1.0.0.zip`
- `weibo-echo-graph-1.0.0.zip.sha256`

如果只有 ZIP 没有 `.sha256`，或哈希不一致，停止安装并从官方 Release 重新下载。

## 三、安装前检查

### 环境

- Windows 10/11；
- PowerShell 7，命令为 `pwsh`；
- Python 3.10+；
- 至少 100 MB 临时空间；
- 合成验证阶段可以完全断网。

### 不需要准备的东西

- 不需要真实微博账号；
- 不需要微博 Cookie、Token 或浏览器存储；
- 不需要模型权重、GPU、Node.js 或数据库；
- 不需要先授权任何发布权限。

## 四、安装包完整性验证

在下载目录打开 PowerShell 7：

```powershell
$zip = '.\weibo-echo-graph-1.0.0.zip'
$sidecar = "$zip.sha256"
$expected = (Get-Content -LiteralPath $sidecar -Raw -Encoding UTF8).Split(' ', [System.StringSplitOptions]::RemoveEmptyEntries)[0].ToLowerInvariant()
$actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $zip).Hash.ToLowerInvariant()
[pscustomobject]@{ Expected = $expected; Actual = $actual; Match = ($expected -eq $actual) }
```

只有 `Match=True` 才继续。

解压：

```powershell
Expand-Archive -LiteralPath $zip -DestinationPath .\echograph-release
Set-Location .\echograph-release\weibo-echo-graph
```

再检查发行清单：

```powershell
$manifest = Get-Content .\MANIFEST.json -Raw -Encoding UTF8 | ConvertFrom-Json
$bad = foreach ($item in $manifest.files) {
  $path = Join-Path (Get-Location) ($item.path -replace '/', '\')
  if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { "MISSING $($item.path)"; continue }
  $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant()
  if ($hash -ne $item.sha256 -or (Get-Item -LiteralPath $path).Length -ne $item.bytes) { "MISMATCH $($item.path)" }
}
if ($bad) { $bad; throw '发行清单校验失败' } else { 'MANIFEST_PASS' }
```

## 五、安装 Skill

### 安装到 Codex

先预演：

```powershell
pwsh -NoProfile -File .\install.ps1 -TargetPlatform Codex -WhatIf
```

确认目标是当前用户的 `.codex\skills\weibo-echo-graph` 后执行：

```powershell
pwsh -NoProfile -File .\install.ps1 -TargetPlatform Codex
```

如果目标目录已经存在，安装器会停止，不会覆盖。请先人工核对旧版、备份并明确处理；不要为了“安装成功”关闭路径安全检查。

### 安装到其他 Agent

找到该宿主官方文档指定的 Skill 根目录，然后执行：

```powershell
pwsh -NoProfile -File .\install.ps1 -TargetPlatform Custom -DestinationRoot 'C:\path\to\skills'
```

当前只有 Codex 完成实际 smoke；其他宿主必须把状态写成“待实机验证”，不能写“全平台兼容”。

## 六、第一阶段：10 分钟合成验收

执行：

```powershell
pwsh -NoProfile -File .\verify.ps1
```

这一步不联网、不调用微博、不发布内容。它会使用明确标记为 `synthetic` 的数据跑完整闭环。

验收清单：

| 检查项 | 合格条件 |
|---|---|
| 自测 | `status=PASS` 且测试数不低于发行说明记录值 |
| 关系图 | `context-graph.json` 存在，`status=READY_FOR_HUMAN_REVIEW` |
| 信号门 | 合成样例得到 `FORMING_SIGNAL`，并保留“规则结果需人工复核” |
| 人工门 | `experiment-card.json` 为 `HUMAN_APPROVED_LOCAL_DRAFT` |
| 写操作 | 所有回执均为 `platform_write_operations=0` |
| 发布授权 | 所有回执均为 `publication_authorized=false` |
| 学习闭环 | `learning-card.json` 为 `LOCAL_LEARNING_CARD` |
| 因果边界 | 回执明确 `causal_claim_authorized=false` |

如果任一项失败，产品验证结论必须是 `HOLD`，不要连接真实账号。

## 七、第二阶段：真实运营验证

### 1. 选一个低风险问题

示例：

- “用户开始关心 AI 客服的落地证据吗？”
- “本人最近三条教程的评论，主要卡在步骤、适用对象还是可信度？”

禁止：政治人物/政党监控、私人联系方式搜集、个人潜客评分、跨平台身份拼接、自动私信和自动发布。

### 2. 用官方 CLI 做只读预检

通过微博官方 weibo-cli 或官方 Skill wrapper 执行 `Preflight` 和 `Inventory`。记录：

- 当前登录账号别名；
- CLI 服务状态与可用 GET 命令；
- 当前额度；
- 本轮允许的关键词、时间窗、请求数和最晚执行时间。

不要把 Token、Cookie、签名 URL、浏览器存储或完整个人身份写入报告。

### 3. 设计可比窗口

至少两个不重叠窗口，时长差不超过 10%。例如：

- A 窗口：10:00–16:00；
- B 窗口：次日 10:00–16:00。

第一窗只能是 `WATCH_ONLY`。要标记 `FORMING_SIGNAL`，后窗还必须同时出现新的独立作者、不同内容指纹和更高的单位时间提及率。

### 4. 限定只读调用

典型官方路由包括：

- `search statuses/limited`：公开关键词讨论；
- `statuses user_timeline/biz`：本人或公开账号内容；
- `comments show/biz`、`comments to_me/biz`：评论反馈；
- `statuses repost_timeline/biz`：转发语境；
- 创作者指标 GET：结果观察。

每次调用必须绑定命令、参数、时间窗、失效时间、额度上限和响应文件 SHA-256。计划过期即停止，不能用旧计划补跑付费请求。

### 5. 正常化与匿名化

将完成回执和响应文件写入 manifest，再运行：

```powershell
python -B .\skills\weibo-echo-graph\scripts\normalize_cli_export.py --manifest <MANIFEST_JSON> --output <NORMALIZED_JSON>
```

人工抽查：

- 原始响应哈希与回执一致；
- 作者已变为不可逆别名；
- 电话、邮箱和站外消息链接没有进入公开输出；
- 不含政治主题或敏感个人数据；
- 没有把重复作者或复制内容算成多个信号。

### 6. 生成关系图

```powershell
python -B .\skills\weibo-echo-graph\scripts\build_echo_graph.py --input <NORMALIZED_JSON> --output-dir <NEW_EMPTY_DIR>
```

运营人员逐个点击/核对候选所引用的 evidence ID，回答：

1. 两个窗口是否真的可比？
2. 新作者和新内容是否独立？
3. 需求或叙事缺口是否至少有两个来源支持？
4. 是否存在相反证据？
5. 这个结论能否被一条明确结果推翻？

### 7. 人工批准一个实验

只有运营人员补齐以下字段后才可生成本地实验卡：

- 假设；
- 目标受众；
- 内容形式；
- 基线；
- 成功指标；
- 证伪条件；
- 观察窗；
- 停止条件；
- 风险确认和审核理由。

即使生成 `HUMAN_APPROVED_LOCAL_DRAFT`，它也不是发布授权。平台发布仍需单独确认具体账号、正文、媒体、话题、AI 声明与发布时间。

### 8. 回读并关闭实验

观察窗结束后，只读取预先定义的指标和评论证据。完成 outcome JSON 后运行：

```powershell
python -B .\skills\weibo-echo-graph\scripts\record_experiment_outcome.py --experiment-card <EXPERIMENT_CARD_JSON> --outcome <OUTCOME_JSON> --output-dir <NEW_EMPTY_DIR>
```

结果只能是：

- `SUPPORTED`
- `NOT_SUPPORTED`
- `INCONCLUSIVE`
- `STOPPED`

下一步只能是 `CONTINUE / REFRAME / RETEST / STOP`。不要写“证明标题导致增长”或“确认用户一定需要”，除非另有真正的因果实验设计。

## 八、一次真实验收的合格标准

建议至少完成两个完整周期再评估实用性。每周期记录：

- 从观察结束到实验卡完成所需时间；
- 候选中被运营人员判为有用的比例；
- 每个结论能否在两分钟内追到原始回执；
- 是否减少了多人重复整理评论的时间；
- 实验是否有明确失败条件；
- 结果不支持时，团队是否真的选择停止或重构。

产品价值成立的最低证据不是“输出看起来专业”，而是：

1. 运营人员能更快找到下一条值得测试的内容问题；
2. 每个建议都有来源、反证和失败条件；
3. 测试后能形成可复用学习，而不是继续堆摘要；
4. 系统没有越权写微博、泄露隐私或把相关性包装成因果。

## 九、常见误解

- **“它会自动抓全网吗？”** 不会。它只处理用户批准并由官方 CLI 返回的证据。
- **“它会帮我找到潜客联系方式吗？”** 不会。产品只做匿名需求聚类，不做个人线索和外联。
- **“显示 FORMING_SIGNAL 就一定会火吗？”** 不是。它只是一个需人工复核的早期信号。
- **“生成实验卡就会自动发微博吗？”** 不会。所有平台写操作都需要新的精确授权。
- **“合成测试通过就是线上有效吗？”** 不是。合成测试只证明软件闭环和安全门可复现。

## 十、卸载与回滚

本发行版不提供自动删除脚本。卸载前先确认目标是你安装的 `weibo-echo-graph` 目录，保留需要的本地实验回执，再由你人工移动到备份或回收站。不要对整个 Skill 根目录执行递归删除。

遇到问题时，请提交不含真实微博正文、Token、Cookie、签名 URL、联系方式或绝对私人路径的最小复现。安全问题见 [SECURITY.md](SECURITY.md)，数据边界见 [PRIVACY.md](PRIVACY.md)。

