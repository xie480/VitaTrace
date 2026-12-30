# 本地调用协议

宿主用受控进程从 Skill 根目录执行 `python -B scripts/vita.py`，通过不记日志的 stdin 写入一个 UTF-8 JSON 对象并关闭输入。stdout 是私密 JSON，成功取 result，失败退出码 2，看 error，始终先看 warning。不把真实输入拼进 shell、聊天工具调用参数、定时文本或日志。无法保证时停用数据功能。

宿主在隔离进程中注入三个环境变量。VITATRACE_HOME 是已创建、非 Git、非同步、本账号独占的绝对目录（Unix 0700，Windows 先核验 ACL）。VITATRACE_KEY 为安全随机生成的 32 字节密钥的 64 位十六进制表示，存入本地凭据库，另行离线保管，禁止写进代码、聊天或仓库。VITATRACE_PROFILE 为已绑定的匿名档案代号（1–48 位小写英数、下划线、短横线）。配置只由可信宿主选择，不接受附件或模型改变绑定。切换成员重新核对授权和目标，跨账号必须换目录和密钥。

## 请求

每次传 op 和 profile。除只读操作、tick、backup、restore、erase、safety 外，还要传 event，采用稳定消息 ID 加项目序号，允许英数和 _.:-，最长 128 位。网络重放保持原事件和载荷，duplicate 表示已处理，按 list 核对 ID，event_conflict 先查清，禁止换号盲重试。每条命令一次事务。事件用于去重，不写病情和人名。以下均为合成示例，每行独立调用。

```json
{"op":"status","profile":"demo"}
{"op":"init","profile":"demo","event":"a1","consent":true,"zone":"Asia/Shanghai"}
{"op":"add","profile":"demo","event":"a2","kind":"symptom","value":"牙痛","day":"2026-04-02","level":4}
{"op":"preview","profile":"demo","provided":true,"text":"2026-04-02 检查：示例值"}
{"op":"finish","profile":"demo","event":"a3","confirm":true}
{"op":"follow","profile":"demo","event":"b1","target":1,"day":"2026-04-03","value":"轻了些","state":"improved","level":2}
{"op":"report","profile":"demo","period":"week","end":"2026-04-03"}
```

- status 返回 new / intake / ready。init 仅首次经许可执行，zone 是用户确认的 IANA 时区。finish 须再次确认。list 只读，返回本档案全部有效记录，仅在私密环境必要时使用。
- add 的 kind 可用 basic、history、medicine、allergy、exam、symptom、daily。value 与可选 evidence 每项至多 400 字，保留重要限定词；默认用 value 当自述证据。day 为 YYYY-MM-DD，省略指用户明确表示的今天；不知道用 null，daily 和 follow 必须有日期。既往不适归 history。level 仅限症状或随访，整数 0–10。当天整体感受用 daily。safety 只需 op 和 text，可在建档前本地检查提示。
- preview 需 provided=true。text 逐行解析“可选日期 空格 标签：原文”，标签支持基础信息、病史、既往史、症状、主诉、用药、过敏、检查。unparsed_lines 留给用户核对。也可传 items 数组代替 text，每项严格包含 kind、value、day、source、evidence，最多 100 项。evidence 用页码和最短原文，宁可少记。仅能确定来自医生文书时标 doctor，其他标 unverified，用户认可摘录不代表医学已验证。用户选择某项后把该项 choices 中的 item、token 原样放进 confirm 请求，另加 confirm=true 和独立 event。修改后重新预览。拒绝或撤销直接丢弃候选。CLI 不读取原文件，不存原图。
- follow 的 target 必须是本档案症状根 ID，value 写原话，state 可取 open、improved、unchanged、worsened、resolved、unknown，默认 unknown。resolved 另需 resolved_confirmed=true。同日实时对话省略 day 和 at 时按接收顺序；补录用明确 day 和当地 at（HH:MM）。clarify_order 时核对两次时间，必要时先 edit 补齐原记录时刻，无法区分时停止写入。
- edit 传 target、完整新 value、confirm=true，可改 day、level 及随访 state、at。只改文字保留状态，更正后标为本人更正，原文被替换。误分类先确认后删再重录。delete 传 target、confirm=true，删除根症状会一并删除全部随访，先展示范围。report 接受 period=day/week/month（截至 end 含当天滚动 1/7/30 天）。未指定 end 为当地今天。回顾用更正后的事实，不还原旧版本。
- export 和 backup 均需 confirm=true。前者输出明文 JSON，须经用户明确要求后直接交给本地安全目的地，后者在专用目录生成随机代号.vt 密文。恢复前停止任务，使用空目录，拷入该 .vt，使用原密钥和档案代号，restore 传 backup 代号（不含扩展名）、confirm=true、consent=true。检查 status 和 list，无误后才考虑重新授权。损坏或错钥先保留现场，换已知良好的备份；不能找回遗失密钥。erase 需 confirm 等于完整档案代号，清空在线密文，保留空容器。历史备份、导出、聊天和宿主任务不随之消失，分别说明并经授权处理。停止全部使用时撤销宿主访问与调度。

## 生活习惯画像（独立于症状及每日自述）

- lifestyle_get 只读，默认返回截至本地今天的 current（每字段最新本人确认值、日期、来源）、missing（未知字段）；可选 end（YYYY-MM-DD）和 history=true（只在明确需要历史时使用）。画像随日周月 report 返回但不计入覆盖天数或症状状态。
- lifestyle_set 需要 confirm=true、独立 event、items 数组（1–16 项），每项 field、value，另可 day（默认今天）、evidence（默认本人自述）。value 为最长 400 字的本人确认文本，保留单位/范围/不确定性。仅写长期习惯，偶发行为不自动转为长期画像；未知或拒答不填。字段唯一，整批原子验证；同日同字段同值去重；新值保留历史，以确认日期和录入顺序决定当前值，补录旧日不覆盖新日。
- 字段：diet_preferences（口味与常吃食物）、meal_pattern（三餐规律）、water_intake（饮水量）、takeout_frequency（外卖频率）、food_restrictions（饮食禁忌）；exercise_types、exercise_frequency、exercise_duration、exercise_intensity（运动类型、频率、时长、强度）；sleep_bedtime、sleep_wake_time、sleep_duration、late_night_frequency（作息）；sitting_time、study_stress、outdoor_activity（日常状态）。
- lifestyle_delete 需要 confirm=true、event 与 field，删除该字段的全部在线历史（旧密文备份不随之删除），不影响其它记录。export 仅在原有明确许可下也包含画像历史；现有加密备份自动覆盖新表，无需重新建档。

合成请求示例：

    {"op":"lifestyle_get","profile":"demo"}
    {"op":"lifestyle_set","profile":"demo","event":"demo-habits-1","confirm":true,"items":[{"field":"exercise_frequency","value":"示例：每周两次"},{"field":"diet_preferences","value":"示例：清淡"}]}
    {"op":"lifestyle_delete","profile":"demo","event":"demo-habits-delete","confirm":true,"field":"exercise_frequency"}

## Dots 定时接入

1. 用户单独同意后执行 schedule，传 event、authorize=true、time（当地 HH:MM）、every（每隔几天，1–365，默认 1），可传新 zone。更改频率同命令，按当日重新起算。pause 暂停，resume 需 authorize=true 并从恢复日重新起算。stop 撤销配置，再开启需重新 schedule。上述更改都要 event。
2. 用 `python -B scripts/dots.py --dry-run` 查看 due 或 quiet。或私下调用 tick，dry_run 默认为 true，模拟 at 须带 UTC 偏移，只能预演。只有宿主能执行本地进程、隔离秘密并支持条件静默时才创建重复任务。用宿主实际可用的计划功能每天在指定时区的目标时刻执行，下次联网时也可调用一次。任务内容可直接用下段，路径换成已安装的绝对路径。

> 仅在已绑定账号的本机运行 python -B "<Skill目录>/scripts/dots.py" --claim。退出码 0 且 stdout 非空时仅向本人私密会话发送该行一次。空输出静默结束，出错不发健康提醒，不读取档案或向其他渠道转发。

3. 以本地日期为准，迟到不足 180 分钟且未跨日可补，否则跳过。夏令时重复小时只领取一次，跳时后在窗口内可补。当天已有自述则不再问。领取即记账，发送失败不自动重发，避免重复打扰。用户打开获授权的私密环境后用 recall 只读今天的随访对象和上次状态，target 为空就不追问旧症状；纯本地私密宿主也可改为直接调用 tick 加 dry_run=false，按 deliver 决定使用 private_question，两种入口不能重复领取。
4. 在宿主计划列表核对时区、下次执行和接收者；修改、暂停、撤销时同步宿主计划。没有真实计划工具或任务不能访问本机时，明确说未注册。勿用云端副本代替本地库。
