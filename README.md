<p align="center">
  <img src="assets/vitatrace.png" width="144" height="144" alt="生息标志，两片叶子组成字母 V">
</p>

<h1 align="center">VitaTrace · 生息</h1>

<p align="center"><strong>简体中文</strong> · <a href="README.en.md">English</a></p>

<p align="center">
  <strong>面向 Dots 的个人健康记录与随访助手</strong><br>
  用对话记录每天的感受，在下一次问候时接着聊。
</p>

<p align="center">
  <a href="#快速开始">快速开始</a> ·
  <a href="#定时问询">定时问询</a> ·
  <a href="#隐私与数据管理">隐私与数据管理</a> ·
  <a href="vitatrace/references/protocol.md">命令参考</a>
</p>

## 生息如何跟进一次不适

你可以从一句“今天牙疼”开始。生息会把你确认过的描述记入本机档案。开启定时问询后，下次进入私密对话时，它会优先问起还没解决的问题。

> **生息**　昨天那颗牙，今天还疼吗？
>
> **你**　好多了，就是吃东西时还有点疼。
>
> **生息**　我记成“比昨天轻，吃东西时还疼”，下次再问问这颗牙。这样记准确吗？

这次变化会记为**减轻**。只有你明确确认不再疼，生息才会结束这次跟进。没回复的日子会标为情况未知。

| 使用场景 | 生息会怎么做 |
| :--- | :--- |
| 建立档案 | 从对话或脱敏报告开始，按需记录基础情况、病史、症状、用药、过敏和检查。任何一项都可以跳过。 |
| 生活习惯画像 | 独立维护已确认的饮食、运动、作息与日常状态（16 项），按日期更新、留存历史；未知不推断，旧档案无须重建。 |
| 核对报告 | 逐项展示日期、摘录和出处，只保存你确认的内容。自述、医生文书和未核实摘录分别标注。 |
| 持续随访 | 每次优先跟进一项不适，保留历次变化。当天已经记录感受时，跳过例行问询。 |
| 回顾变化 | 查看日报、近 7 天或近 30 天的记录。摘要列出症状变化、记录编号、缺失天数和待随访事项。 |

## 快速开始

### 1. 安装本地 Skill

需要 Python 3.11 或更高版本，且内置 SQLite 支持 `serialize` 和 `deserialize`。以下示例使用 PowerShell 7。请在仓库根目录、供本地宿主使用的 Python 环境中运行。

```powershell
python -B -m pip install --no-cache-dir -r vitatrace/requirements.txt
```

将整个 [`vitatrace/`](vitatrace/) 目录复制到本地 Skills 目录，保留 `SKILL.md`、`scripts/` 和 `references/` 的相对位置。使用 Codex 默认目录时，入口应为 `~/.codex/skills/vitatrace/SKILL.md`。如已安装，可直接在新会话中试用。

> 用 $vitatrace 介绍一下建档流程，先不要记录任何内容。

### 2. 配置私密存储

首次保存前，由可信的本地启动器向进程提供以下环境变量。请将密钥保存在凭据库中，避免写入对话、脚本或仓库。

| 环境变量 | 配置要求 |
| :--- | :--- |
| `VITATRACE_HOME` | 已创建的私有目录绝对路径，位于 Git 仓库、公共目录和同步盘之外。 |
| `VITATRACE_PROFILE` | 绑定当前成员的匿名代号。切换成员前确认目标档案。 |
| `VITATRACE_KEY` | 随机生成的 32 字节密钥，以 64 个十六进制字符表示。与备份分开保管。 |

如果暂时无法提供私密输入通道，可以先用[合成数据运行示例](#本地验证)。

### 3. 完成首次建档

同意保存后，先确认所在时区，再选择从对话、报告或两者结合开始。生息会在建档结束前回读待保存的内容。你可以纠正描述、跳过未知项，也可以下次继续。

报告支持带标签的文本和结构化摘录。图片与扫描版 PDF 需要宿主提供经授权的本地识别能力。CLI 不会主动扫描文件或调用在线识别服务。

## 定时问询

**建档和定时问询分别授权。** 安装 Skill 或完成建档都不会自动发送消息。你可以指定当地时间和间隔，例如“每天晚上九点问问我，如果当天已经记过就不用问了”。

1. **保存偏好**　确认时间、时区、间隔和接收渠道后，用 `schedule` 保存本地设置。
2. **预演**　在已配置环境变量的 Skill 目录运行 `python -B scripts/dots.py --dry-run`。`due` 表示已到问询时间，`quiet` 表示本次保持静默。预演不占用当天的提醒名额。
3. **注册计划**　确认宿主能在本机执行命令，且能在输出为空时保持静默。按[调度协议](vitatrace/references/protocol.md#dots-定时接入)配置 `--claim`，在 Scheduled 中核对接收者和下次执行时间。

通知只显示“今天方便聊两句吗？”。进入私密会话后，`recall` 才读取当天要跟进的症状。离线后若在约定时间起 3 小时内恢复且没有跨日，可补问一次。当天领取后即使投递失败也不会重发。

需要调整时，用 `pause` 暂停、`resume` 恢复或 `stop` 撤销，并同步修改宿主计划。CLI 不常驻后台。有关本机访问和计划管理，参见 [OpenAI 的 Dot 使用说明](https://help.openai.com/en/articles/20001530-getting-started-with-your-dot)。

## 隐私与数据管理

生息的本地 CLI 在内存中处理 SQLite 业务数据，落盘前使用 AES-256-GCM 加密。一个可信账号可以管理多个档案，不同账号应使用独立目录和密钥。

| 操作 | 数据如何变化 |
| :--- | :--- |
| 更正与删除 | `edit` 会标明本人更正。用 `delete` 删除一项症状时，其关联随访也会删除。 |
| 导出与备份 | `export` 输出明文 JSON，仅交给可信的本地目的地。`backup` 生成加密的 `.vt` 文件。 |
| 恢复 | `restore` 只写入空档案，需要原密钥和原档案代号。恢复后需重新授权问询。 |
| 清空档案 | `erase` 清空当前档案。已有备份、历史导出、聊天记录和宿主计划需分别处理。 |

> [!IMPORTANT]
> 加密保护本地存储。聊天、终端日志和宿主进程可能接触明文。Windows 用户还需限制目录访问权限。请勿向未经授权的云端会话或有日志的命令行提供真实健康资料。

### 医疗使用边界

生息仅用于记录与沟通，不能诊断、开药、调整剂量或替代急救。关键词检查可能漏报和误报。安全提示参考 NHS 的[胸痛](https://www.nhs.uk/symptoms/chest-pain/)、[呼吸困难](https://www.nhs.uk/symptoms/shortness-of-breath/)与[牙痛](https://www.nhs.uk/symptoms/toothache/)，生活建议参考 [CDC 睡眠指南](https://www.cdc.gov/sleep/about/index.html)。运行时不联网。

## 本地验证

在仓库根目录打开独立的 PowerShell 7 会话。测试使用虚构记录、随机密钥和独立临时目录，无需配置真实档案。

```powershell
$env:VITATRACE_TEST_ROOT = 'D:\Codex\VitaTrace-tests'
New-Item -ItemType Directory -Force $env:VITATRACE_TEST_ROOT | Out-Null
$env:TEMP = $env:VITATRACE_TEST_ROOT
$env:TMP = $env:TEMP
$env:PYTHONUTF8 = '1'
python -B -m unittest discover -s tests -v
```

<details>
<summary>展开 CLI 示例 · 建档、记录牙痛、预演问询并生成日报</summary>

接着在同一测试会话运行。以下密钥仅在当前会话有效，请勿用于真实档案。预演应返回 `due: true` 和 `deliver: false`，日报中应能看到牙痛仍待跟进。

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

</details>

**已验证**　Windows、Python 3.13.7、SQLite 3.50.4、cryptography 46.0.5、tzdata 2025.3。14 项[合成测试](tests/test_vita.py)通过，覆盖 CLI 端到端流程、并发去重、夏令时、迟到补录、附件确认、错误密钥、删改与损坏备份恢复。Skill 结构校验通过。

**Dots 云端验证**　Linux、Python 3.12.16、SQLite 3.55.0、cryptography 50.0.0，独立的非 Git 私有测试目录内 14 项合成测试全部通过。云端部署时定时任务可直接调用已核验的 Skill 入口；若默认 Skills 目录只读，可使用独立用户目录并显式指定入口，不应放宽档案目录的安全检查。已验证真实定时任务的注册；未完成用户授权与首次建档前保持静默。

**尚未验证**　真实医疗资料处理、OCR 精度、实际后台唤醒与消息送达、长期云端档案持久性。

## 设计参考

生息的代码、协议和测试样本均独立编写。以下许可适用于各自的参考项目。

- [MediWise](https://github.com/JuneYaooo/mediwise-health-suite) · [MIT](https://github.com/JuneYaooo/mediwise-health-suite/blob/HEAD/LICENSE)<br>
  参考本地 SQLite 档案、附件确认和 [健康事项的随访生命周期](https://github.com/JuneYaooo/mediwise-health-suite/blob/af1f8d8cdff1545cb7e83516bcc3c1028e8dfff0/mediwise-health-tracker/scripts/health_memory.py)。
- [Health Skill](https://github.com/googlarz/health-skill) · [MIT](https://github.com/googlarz/health-skill/blob/HEAD/LICENSE)<br>
  参考[自然对话建档与日常问询](https://github.com/googlarz/health-skill/blob/HEAD/SKILL.md)。
- [Tula](https://github.com/realactivity/tula) · [Apache-2.0](https://github.com/realactivity/tula/blob/HEAD/LICENSE)<br>
  参考[私密工作区与渠道隔离](https://github.com/realactivity/tula/blob/3192a76c24fc83701a5e5394c02567e3af6cc659/docs/security-model.md)、每日摘要和长期变化。上游的 health-records 与 wren 保留 MIT 条款，商标另计。

## 许可与第三方依赖

本项目的原创软件代码、文档和测试按 [MIT License](LICENSE) 发布。该许可不授予品牌标志、商标或第三方作品的授权。上文列出的设计参考仍适用各自的许可证。

运行时依赖由用户单独安装，发行包不捆绑第三方依赖或真实健康数据：

- [cryptography](https://github.com/pyca/cryptography/blob/main/LICENSE)：Apache-2.0 或 BSD-3-Clause 双重许可。
- [tzdata](https://github.com/python/tzdata/blob/master/LICENSE)：Apache-2.0；其 IANA 时区数据依原始授权分发。

---

<p align="center">
  <a href="vitatrace/SKILL.md">对话规范</a> ·
  <a href="vitatrace/references/protocol.md">CLI 与调度协议</a> ·
  <a href="tests/test_vita.py">测试用例</a>
</p>
