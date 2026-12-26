# VitaTrace · 生息

**让下一次关心接得上上一次。** 面向 Dots 的私人健康记录 Skill，支持中文对话、报告核对、持续随访和本地回顾。

> 昨天你说牙疼，今天那颗牙还疼吗？
>
> 轻多了，不过吃东西还有点疼。
>
> 那我记成“比昨天轻，吃东西时还疼”，先保留这件事。今天还有别的不舒服吗？

在这个例子里，“轻多了”只记为减轻。用户确认不再疼时才结束跟进。没有回复的日子保持空白。

[对话规则](vitatrace/SKILL.md) · [完整命令与 Dots 接入](vitatrace/references/protocol.md) · [合成测试](tests/test_vita.py)

## 能做什么

|想做的事|怎么做|
|---|---|
|第一次见面|先解释用途并征得同意。可先聊天、先给一份脱敏报告，或交替进行。基础信息、病史、症状、用药、过敏和检查均可跳过。|
|核对报告|按项查看日期、证据和来源。确认哪一项才保存哪一项。支持带标签文本和宿主提供的结构化摘录。图片与扫描 PDF 需获准的本地识别能力。|
|主动问候|完成建档后另行授权。按本地时区与间隔轮换未解决的问题。当天已记录就不再打扰。|
|回看变化|日报、滚动 7 天和 30 天回顾列出记录编号、原话、变化次数、缺失天数和待跟进事项。|
|掌握数据|可以更正、删除、导出、备份恢复、暂停、恢复或撤销问询。|

## 先用合成数据验证

在仓库根目录用 PowerShell 7 和 Python 3.11+（需 SQLite serialize/deserialize 支持）。依赖装入专用 Python 环境。已具备依赖时跳过 pip。

```powershell
$env:VITATRACE_TEST_ROOT = 'D:\Codex\VitaTrace-tests'
New-Item -ItemType Directory -Force $env:VITATRACE_TEST_ROOT | Out-Null
$env:TEMP = $env:VITATRACE_TEST_ROOT
$env:TMP = $env:TEMP
$env:PYTHONUTF8 = '1'
python -B -m pip install --no-cache-dir -r vitatrace/requirements.txt
python -B -m unittest discover -s tests -v
```

下面只用于演示，在独立 PowerShell 会话运行。密钥随会话丢失，切勿用于真实数据。示例只预演，没有发送渠道。

```powershell
$env:VITATRACE_HOME = (New-Item -ItemType Directory (Join-Path $env:VITATRACE_TEST_ROOT (New-Guid))).FullName
$env:VITATRACE_PROFILE = 'demo'
$env:VITATRACE_KEY = python -B -c "import secrets; print(secrets.token_hex(32))"
$cli = 'vitatrace/scripts/vita.py'
'{"op":"init","profile":"demo","consent":true,"zone":"Asia/Shanghai","event":"a"}' | python -B $cli
'{"op":"add","profile":"demo","event":"b","kind":"symptom","day":"2026-04-02","value":"牙痛"}' | python -B $cli
'{"op":"finish","profile":"demo","event":"c","confirm":true}' | python -B $cli
'{"op":"schedule","profile":"demo","event":"d","time":"09:00","authorize":true}' | python -B $cli
'{"op":"tick","profile":"demo","dry_run":true,"at":"2099-01-01T09:10:00+08:00"}' | python -B $cli
'{"op":"report","profile":"demo","end":"2026-04-02"}' | python -B $cli
```

## 交给 Dots

将仓库中的 `vitatrace/` 作为完整 Skill 安装至本地 Skills 目录。新会话先试“用 $vitatrace 解释怎样建档，先别记录”。[OpenAI 的 Dot 使用说明](https://help.openai.com/en/articles/20001530-getting-started-with-your-dot)介绍了本机访问和 Scheduled。云端运行环境与本机权限需分别确认。

1. 在本机可信启动器中配置 VITATRACE_HOME、VITATRACE_PROFILE 和 VITATRACE_KEY，见[协议](vitatrace/references/protocol.md)。密钥与备份分开保管。没有安全输入通道时仅使用合成数据。
2. 完成 status → init → add 或 preview/confirm → finish。收到本人另行授权才执行 schedule。该命令只保存本地设置。
3. 在安装目录用 `python -B scripts/dots.py --dry-run` 预演。具备本地执行与条件静默能力后，按协议注册 `--claim`。仅转发非空通用通知，私下接续用 recall。离线可在当天约定时间后 3 小时内补一次，跨天不补发。领取后发送失败也不重发。
4. 在 Scheduled 核对任务，暂停用 pause，恢复用 resume，撤销用 stop，同步修改宿主任务。CLI 不在后台常驻，未配置宿主任务不会自动发送。

## 隐私与医疗边界

- 一个可信账号可管理多个匿名档案。SQLite 业务表在内存处理，磁盘使用 AES-256-GCM 认证加密快照。真实目录必须避开 Git、同步盘、公共路径和工具日志。Windows 由宿主限制目录 ACL，拥有同账号执行权限的进程仍可能看到密钥与明文。请勿把真实资料粘贴到有日志的命令行或未经授权的云端对话。
- export 是私密明文，backup 是密文。restore 只写空档案，需原密钥，恢复后须重新授权。erase 不会清理独立备份、聊天或历史导出。具体参数与恢复检查见协议。
- 用于记录与沟通，不能诊断、开药、调整剂量或替代急救。关键词检查可能漏报和误报。安全提示参考 NHS 的[胸痛](https://www.nhs.uk/symptoms/chest-pain/)、[呼吸困难](https://www.nhs.uk/symptoms/shortness-of-breath/)与[牙痛](https://www.nhs.uk/symptoms/toothache/)，生活建议参考 [CDC 睡眠指南](https://www.cdc.gov/sleep/about/index.html)。运行时不联网。

## 验证记录

Windows / Python 3.13.7 / SQLite 3.50.4 / cryptography 46.0.5 / tzdata 2025.3。14 项合成测试通过，包含真实 CLI 子进程、并发、夏令时、迟到补录、签名确认、错钥、删改与损坏备份恢复。Skill 结构校验通过。未验证真实医疗资料、OCR 精度、云端安装、后台唤醒或消息送达。

## 设计参考与许可

|项目|查阅内容与边界|独立实现|
|---|---|---|
|[MediWise](https://github.com/JuneYaooo/mediwise-health-suite) · [MIT](https://github.com/JuneYaooo/mediwise-health-suite/blob/HEAD/LICENSE)|README 的附件核对和本地 SQLite，[health_memory.py](https://github.com/JuneYaooo/mediwise-health-suite/blob/af1f8d8cdff1545cb7e83516bcc3c1028e8dfff0/mediwise-health-tracker/scripts/health_memory.py) 的到期、未解决和关闭条件|签名预览、症状根记录与多次随访|
|[Health Skill](https://github.com/googlarz/health-skill) · [MIT](https://github.com/googlarz/health-skill/blob/HEAD/LICENSE)|README、[SKILL.md](https://github.com/googlarz/health-skill/blob/HEAD/SKILL.md) 的自然记录和 check-in|一次一问，含糊时核对对象，缺失不填|
|[Tula](https://github.com/realactivity/tula) · [Apache-2.0](https://github.com/realactivity/tula/blob/HEAD/LICENSE)|README 的私密工作区、每日摘要与长期信号，[安全模型](https://github.com/realactivity/tula/blob/3192a76c24fc83701a5e5394c02567e3af6cc659/docs/security-model.md) 的渠道限制。上游声明 health-records 和 wren 保留 MIT 条款，商标另计|不接邮箱，通用提醒与私密回顾分离|

逐份查阅 LICENSE，仅借鉴交互与数据组织方式。代码、协议、测试及虚构样本独立编写，未复制上游实现、病例、受限数据或品牌素材。
