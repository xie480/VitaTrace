"""本地日历、主动问询与基于记录的回顾。"""
import re
from collections import Counter
from datetime import date, timedelta

from records import STATES, episodes, facts
from lifestyle import listing
from vault import require

WINDOW_MINUTES = 180
PERIODS = {"day": 1, "week": 7, "month": 30}
SOURCES = {"self": "自述", "doctor": "医生文书摘录", "unverified": "未核实摘录", "correction": "本人更正"}
SLEEP = "https://www.cdc.gov/sleep/about/index.html"
CHEST = "https://www.nhs.uk/symptoms/chest-pain/"
BREATH = "https://www.nhs.uk/symptoms/shortness-of-breath/"
TOOTH = "https://www.nhs.uk/symptoms/toothache/"


def alert(text):
    """检查本轮原话，返回条件性紧急提示。关键词不承担诊断或排除风险的职责。"""
    if re.search(r"胸痛|胸口.{0,5}[疼痛紧压]|呼吸困难|喘不[过上]|无法呼吸|窒息|喘不上气|"
                 r"意识不清|突然意识模糊|嘴唇发[紫蓝]|昏倒|吞咽困难|chest pain|can't breathe|"
                 r"difficulty breathing|shortness of breath", text, re.I):
        return ("如果现在突然胸痛持续不缓解、严重呼吸困难、突然意识模糊，或口颈肿胀影响吞咽，"
                "请立即联系当地急救服务，别等日报，也别自己开车。其他新发胸痛或气短也请及时就医。"
                f" NHS {CHEST} {BREATH} {TOOTH}")
    return None


def tick(db, cfg, now, dry):
    """根据当地时间和历史投递决定是否发问。预演不占用投递名额。"""
    require(type(dry) is bool)
    today = now.date()
    day = today.isoformat()
    quiet = {"deliver": False, "due": False}
    if cfg["stage"] != "ready" or not cfg["active"]:
        return quiet
    hour, minute = map(int, cfg["time"].split(":"))
    delay = now.hour * 60 + now.minute - (hour * 60 + minute)
    elapsed = (today - date.fromisoformat(cfg["anchor"])).days
    if not 0 <= delay < WINDOW_MINUTES or elapsed < 0 or elapsed % cfg["every"]:
        return quiet
    if db.execute("SELECT 1 FROM prompts WHERE day=?", (day,)).fetchone():
        return quiet
    rows = facts(db)
    if any(r["day"] == day and r["kind"] in {"daily", "follow", "symptom"}
           and r["source"] in {"self", "correction"} for r in rows):
        return quiet
    asked = dict(db.execute("SELECT target,max(day) FROM prompts GROUP BY target"))
    pending = [(root, last) for root, last in episodes(rows).values() if last["state"] != "resolved"]
    target = None
    question = "今天身体感觉怎么样？有没有哪里不舒服？"
    if pending:
        # 轮换最久未问的事项，避免一次把所有病史都问一遍。
        root, last = min(pending, key=lambda pair: (asked.get(pair[0]["id"], ""), pair[1]["day"] or ""))
        target = root["id"]
        when = "昨天" if last["day"] == (today - timedelta(days=1)).isoformat() else "之前"
        question = f"{when}提到的「{root['value']}」，今天还有吗？和上次比怎么样，有没有新的不舒服？"
    if not dry:
        db.execute("INSERT INTO prompts VALUES(?,?,?)", (day, now.isoformat(), target))
    return dict(deliver=not dry, due=True, day=day, target=target, private_question=question,
                notification="今天方便聊两句吗？")


def report(db, end, period):
    """按截止日重放症状，返回滚动周期文字摘要、证据编号及实际覆盖天数。"""
    count = PERIODS[period]
    start = (end - timedelta(days=count - 1)).isoformat()
    stop = end.isoformat()
    all_rows = facts(db)
    rows = [r for r in all_rows if r["day"] and r["day"] <= stop]
    # 日期未知的主诉仅在有明确日期的随访时用于解释该随访。
    ids = {r["parent"] for r in rows if r["parent"]}
    rows = [r for r in all_rows if r["id"] in ids or r["day"] and r["day"] <= stop]
    roots = episodes(rows)
    entries = [r for r in rows if r["day"] and r["day"] >= start and r["state"] is not None
               or r["kind"] == "daily" and r["day"] >= start]
    coverage = len({r["day"] for r in entries if r["source"] in {"self", "correction"}})
    changes = Counter(r["state"] for r in entries if r["parent"])
    lines = [f"生息 · {start} 至 {stop}", f"有自述的日子 {coverage}/{count}，其余日期情况未知。"]
    if not entries:
        lines.append("这段时间没有可用于判断身体变化的记录。")
    for r in entries:
        label = "当天感受" if not r["state"] else "首次记录"
        if r["parent"]:
            label = roots[r["parent"]][0]["value"] + " · " + STATES[r["state"]]
        level = "" if r["level"] is None else f"（自评 {r['level']}/10）"
        lines.append(f"{r['day']} #{r['id']} {SOURCES[r['source']]} · {label}  {r['value']}{level}")
    pending = [f"#{root['id']} {root['value']}（{STATES[last['state']]}）"
               for root, last in roots.values() if last["state"] != "resolved"]
    lines.append("待随访  " + ("、".join(pending) or "没有已记录的待办"))
    if any(not r["day"] and r["kind"] == "symptom" and r["id"] not in ids for r in all_rows):
        lines.append("另有日期不明的症状，未计入趋势，请核对。")
    if changes:
        lines.append("随访变化  " + "，".join(f"{STATES[k]} {v} 次" for k, v in changes.items()))
    if changes["worsened"]:
        summary = "期间有加重的自述，请留意后续变化，若仍在加重请及时就医。"
    elif changes["unknown"] or not coverage:
        summary = "信息有限，还无法判断整体变化。"
    elif changes:
        summary = "以上变化只对应提到的症状，不能据此判断整体健康。"
    else:
        summary = "目前只有当时的感受，没有足够的对照判断趋势。"
    lines.extend(["整体  " + summary, f"日常建议  条件允许时，尽量每天在相近时间入睡和起床。CDC {SLEEP}"])
    habits = listing(db, stop)
    # 画像快照属于长期背景，绝不计入当期自述覆盖或症状变化。
    if habits["current"]:
        lines.append("生活习惯画像（本人最近确认的长期背景，不是当日行为）：")
        for item in habits["current"]:
            lines.append(f"{item['category']} · {item['label']}：{item['value']}（{item['day']} 确认）")
    lines.append(f"生活习惯画像：{len(habits['current'])} 项已有记录，{len(habits['missing'])} 项未知。")
    warning = alert(" ".join(r["value"] for r in entries))
    if warning:
        lines.insert(0, warning)
    return dict(text="\n".join(lines), days=coverage, changes=dict(changes), pending=pending,
                lifestyle=habits)
