"""建档和增量随访。所有文本都只作数据处理。"""
import hmac
import re
from datetime import date

from vault import require, signature

KINDS = {"basic", "history", "symptom", "medicine", "allergy", "exam", "daily"}
LABELS = {"基础信息": "basic", "病史": "history", "症状": "symptom", "用药": "medicine",
          "过敏": "allergy", "检查": "exam", "主诉": "symptom", "既往史": "history"}
STATES = {"open": "待跟进", "improved": "减轻", "unchanged": "与之前相同",
          "worsened": "加重", "resolved": "本人确认已消失", "unknown": "还不确定"}


def clean(value, limit=400):
    """检查短文本的长度及控制符，返回去除首尾空格的内容。"""
    require(isinstance(value, str) and 0 < len(value.strip()) <= limit and value.isprintable())
    return value.strip()


def day_of(value, today):
    """校验发生日，拒绝未来日期，返回规范日期串。"""
    parsed = date.fromisoformat(value)
    require(parsed <= today and parsed.isoformat() == value, "invalid_day")
    return value


def candidate(item, today):
    """校验单项报告摘录，保留未知日期和未核实标记。"""
    require(set(item) == {"kind", "value", "source", "day", "evidence"})
    require(item["kind"] in KINDS - {"daily"})
    require(item["source"] in {"doctor", "unverified"})
    clean(item["evidence"])
    clean(item["value"])
    if item["day"] is not None:
        day_of(item["day"], today)
    return item


def preview(req, key, today, generation):
    """从本轮提供的标签文本或宿主摘录生成签名预览，不保存附件和候选。"""
    require(req.get("provided") is True, "attachment_permission_required")
    items = req.get("items", [])
    require(isinstance(items, list))
    skipped = []
    if "text" in req:
        require(not items and isinstance(req["text"], str))
        for number, line in enumerate(req["text"].splitlines(), 1):
            if not line.strip():
                continue
            match = re.fullmatch(r"(?:(\d{4}-\d\d-\d\d)\s+)?(\w+)[：:]\s*(.+)", line.strip())
            if not match or match[2] not in LABELS:
                skipped.append(number)
                continue
            items.append(dict(kind=LABELS[match[2]], day=match[1], value=match[3],
                              source="unverified", evidence=f"附件第{number}行 {match[3]}"))
    require(len(items) <= 100)
    choices = []
    for item in items:
        candidate(item, today)
        token = signature(key, ["preview", generation, req["profile"], item])
        choices.append({"item": item, "token": token})
    return {"choices": choices, "unparsed_lines": skipped}


def facts(db):
    """按发生日与录入顺序返回当前档案的有效记录。"""
    return [dict(row) for row in db.execute("SELECT * FROM facts ORDER BY day,parent IS NOT NULL,occurred,id")]


def episodes(rows):
    """将按日期排序的记录聚合为症状及其最后一次随访。"""
    result = {}
    for row in rows:
        if row["kind"] == "symptom":
            result[row["id"]] = (row, row)
        elif row["parent"] is not None:
            root = result[row["parent"]][0]
            result[row["parent"]] = (root, row)
    return result


def existing(db, target):
    """按正整数主键获取本档案记录，不存在时拒绝操作。"""
    require(type(target) is int and target > 0)
    row = db.execute("SELECT * FROM facts WHERE id=?", (target,)).fetchone()
    require(row is not None, "not_found")
    return dict(row)


def follow_time(db, req, parent, day, current_id=0):
    """校验同日随访的本地时刻。补录排序不明时要求核对先后。"""
    at = req.get("at")
    if at is not None:
        require(re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", at))
    previous = db.execute("SELECT occurred FROM facts WHERE parent=? AND day=? AND id<>?",
                          (parent, day, current_id)).fetchall()
    if previous and ("day" in req or at or any(r[0] for r in previous)):
        require(at and all(r[0] and r[0] != at for r in previous), "clarify_order")
    return at


def record(db, req, today, stamp, key, config):
    """校验自述、附件确认或随访并返回新增 ID，模糊回复不关闭事项。"""
    op = req["op"]
    parent = None
    occurred = None
    state = None
    level = req.get("level")
    require(level is None or type(level) is int and 0 <= level <= 10)
    if op == "confirm":
        item = candidate(req["item"], today)
        token = signature(key, ["preview", config["generation"], req["profile"], item])
        require(req.get("confirm") is True and hmac.compare_digest(token, req["token"]), "review_required")
        require(level is None)
        # 同一份摘录即使在新消息中重复确认，也只写一次。
        if db.execute("SELECT 1 FROM events WHERE id=?", ("@" + token,)).fetchone():
            return {"duplicate": True}
        db.execute("INSERT INTO events VALUES(?,?)", ("@" + token, token))
    else:
        value = clean(req["value"])
        require(req.get("source", "self") == "self")
        kind = "follow" if op == "follow" else req["kind"]
        require(kind in KINDS or op == "follow")
        day = req.get("day", today.isoformat())
        if day is not None:
            day_of(day, today)
        item = dict(kind=kind, value=value, day=day, source="self",
                    evidence=clean(req.get("evidence", value)))
    kind = item["kind"]
    if kind in {"daily", "follow"}:
        require(config["stage"] == "ready" and item["day"], "complete_first")
    if kind == "symptom":
        # 报告中的历史主诉不自动当作现症。
        state = "open" if op == "add" and item["day"] else "unknown"
    elif kind == "follow":
        parent = req["target"]
        root = existing(db, parent)
        require(root["kind"] == "symptom" and (not root["day"] or item["day"] >= root["day"]))
        occurred = follow_time(db, req, parent, item["day"])
        state = req.get("state", "unknown")
        require(state in STATES)
        if state == "resolved":
            require(req.get("resolved_confirmed") is True, "resolution_required")
    else:
        require(level is None)
    cursor = db.execute("""INSERT INTO facts(kind,value,source,evidence,day,created,parent,state,level,occurred)
        VALUES(:kind,:value,:source,:evidence,:day,:created,:parent,:state,:level,:occurred)""",
                        dict(item, created=stamp, parent=parent, state=state, level=level, occurred=occurred))
    return {"id": cursor.lastrowid, "state": state}


def revise(db, req, today, stamp):
    """按确认范围删除或修正记录，修正后来源改为本人更正，避免冒充原报告。"""
    row = existing(db, req["target"])
    require(req.get("confirm") is True, "confirmation_required")
    if req["op"] == "delete":
        before = db.total_changes
        db.execute("DELETE FROM facts WHERE id=?", (row["id"],))
        return {"deleted": db.total_changes - before}
    value = clean(req["value"])
    day = req.get("day", row["day"])
    if day is not None:
        day_of(day, today)
    if row["kind"] in ("daily", "follow"):
        require(day)
    if row["parent"]:
        start = existing(db, row["parent"])["day"]
        require(not start or day >= start)
    if row["kind"] == "symptom" and day:
        require(not db.execute("SELECT 1 FROM facts WHERE parent=? AND day<?", (row["id"], day)).fetchone())
    state = row["state"]
    occurred = row["occurred"]
    if row["parent"]:
        if "at" in req or day != row["day"]:
            occurred = follow_time(db, req, row["parent"], day, row["id"])
        state = req.get("state", row["state"])
        require(state in STATES)
        if state == "resolved" and state != row["state"]:
            require(req.get("resolved_confirmed") is True, "resolution_required")
    else:
        require("state" not in req and "at" not in req)
    level = req.get("level", row["level"])
    require(level is None or state and type(level) is int and 0 <= level <= 10)
    db.execute("""UPDATE facts SET value=?,evidence=?,source='correction',day=?,edited=?,
               state=?,level=?,occurred=? WHERE id=?""", (value, value, day, stamp, state, level, occurred, row["id"]))
    return {"updated": row["id"]}
