"""生息 CLI。仅接受一条 UTF-8 JSON 标准输入，不把健康信息放进参数或日志。"""
import json
import os
import re
import sqlite3
import sys
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from cryptography.exceptions import InvalidTag

from care import alert, report, tick
from lifestyle import delete_field, listing, set_profile
from records import day_of, facts, preview, record, revise
from vault import encode, require, transact

MAX_BYTES = 131072
FIELDS = {
    "init": "consent zone", "status": "", "recall": "", "finish": "confirm", "list": "",
    "preview": "provided items text", "confirm": "confirm item token",
    "add": "kind value day evidence level source", "follow": "target value at day evidence state level resolved_confirmed",
    "edit": "target value at day state level confirm resolved_confirmed", "delete": "target confirm",
    "schedule": "time every authorize zone", "pause": "", "resume": "authorize", "stop": "",
    "tick": "dry_run at", "report": "period end", "backup": "confirm",
    "restore": "backup consent confirm", "export": "confirm", "erase": "confirm",
    "safety": "text",
    "lifestyle_get": "end history", "lifestyle_set": "items confirm",
    "lifestyle_delete": "field confirm",
}


def zone(name):
    """仅接受标准时区名称，未知时不猜系统时区。"""
    require(re.fullmatch(r"[A-Za-z0-9_+/-]{1,80}", name))
    return ZoneInfo(name)


def handle(db, req, now, key):
    """在单档案事务中执行命令，返回私密结果或固定错误码。"""
    op = req["op"]
    stamp = now.isoformat()
    row = db.execute("SELECT data FROM settings").fetchone()
    if op == "init":
        require(not row, "already_initialized")
        zone(req["zone"])
        cfg = dict(stage="intake", consent_at=stamp, zone=req["zone"], active=False,
                   generation=os.urandom(16).hex())
        db.execute("INSERT INTO settings VALUES(?)", (json.dumps(cfg),))
        return {"stage": "intake"}
    cfg = json.loads(row[0])
    local = now.astimezone(zone(cfg["zone"]))
    today = local.date()
    if op == "status":
        return {k: v for k, v in cfg.items() if k != "generation"}
    if op == "lifestyle_get":
        end = day_of(req.get("end", today.isoformat()), today)
        return listing(db, end, req.get("history", False))
    if op == "lifestyle_set":
        return set_profile(db, req, today, stamp)
    if op == "lifestyle_delete":
        return delete_field(db, req)
    if op == "export":
        require(req.get("confirm") is True, "confirmation_required")
        return {"settings": {k: v for k, v in cfg.items() if k != "generation"},
                "facts": facts(db), "prompts": [dict(r) for r in db.execute("SELECT * FROM prompts")],
                "lifestyle": listing(db, today.isoformat(), True)}
    if op in {"edit", "delete"}:
        return revise(db, req, today, stamp)
    if op == "tick":
        dry = req.get("dry_run", True)
        if "at" in req:
            simulated = datetime.fromisoformat(req["at"])
            require(dry is True and simulated.tzinfo is not None)
            local = simulated.astimezone(zone(cfg["zone"]))
        return tick(db, cfg, local, dry)
    if op == "recall":
        require(cfg["stage"] == "ready", "complete_first")
        if not cfg["active"]:
            return {"target": None}
        row = db.execute("""SELECT f.id,f.value FROM prompts p JOIN facts f ON f.id=p.target
                         WHERE p.day=?""", (today.isoformat(),)).fetchone()
        if not row:
            return {"target": None}
        last = db.execute("""SELECT day,state,level FROM facts WHERE parent=?
                          ORDER BY day DESC,occurred DESC,id DESC LIMIT 1""", (row["id"],)).fetchone()
        if last and (last["state"] == "resolved" or last["day"] == today.isoformat()):
            return {"target": None}
        return {"target": row["id"], "symptom": row["value"], "last": dict(last) if last else None}
    if op == "list":
        return {"facts": facts(db)}
    if op == "preview":
        return preview(req, key, today, cfg["generation"])
    if op in {"add", "confirm", "follow"}:
        return record(db, req, today, stamp, key, cfg)
    if op == "finish":
        require(cfg["stage"] == "intake" and req.get("confirm") is True, "confirmation_required")
        cfg.update(stage="ready", finished_at=stamp)
    elif op in {"stop", "pause", "restore"}:
        cfg.update(active=False, paused_at=stamp)
        if op in {"stop", "restore"}:
            for field in ("time", "anchor", "every", "authorized_at"):
                cfg.pop(field, None)
    else:
        require(cfg["stage"] == "ready", "complete_first")
        if op == "report":
            end = day_of(req.get("end", today.isoformat()), today)
            return report(db, date.fromisoformat(end), req.get("period", "day"))
        require(op in {"schedule", "resume"} and req.get("authorize") is True, "authorization_required")
        if op == "schedule":
            require(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", req["time"]))
            every = req.get("every", 1)
            require(type(every) is int and 1 <= every <= 365)
            cfg.update(time=req["time"], every=every, zone=req.get("zone", cfg["zone"]))
        require("time" in cfg, "schedule_required")
        anchor = now.astimezone(zone(cfg["zone"])).date()
        cfg.pop("paused_at", None)
        cfg.update(active=True, anchor=anchor.isoformat(), authorized_at=stamp)
    db.execute("UPDATE settings SET data=?", (json.dumps(cfg),))
    return {"stage": cfg["stage"], "active": cfg["active"]}


def execute(req, now=None):
    """验证命令及宿主档案绑定，测试可从进程内传入受控时钟。"""
    require(type(req) is dict and req["op"] in FIELDS)
    op = req["op"]
    require(set(req) <= {"op", "profile", "event", *FIELDS[op].split()})
    if op == "safety":
        return {"warning": alert(req["text"])}
    require(req["profile"] == os.environ["VITATRACE_PROFILE"], "wrong_profile")
    return transact(req, handle, now or datetime.now(UTC))


def main():
    """执行一次私密请求。失败返回非零码，隐藏原始输入、异常参数和本地路径。"""
    warning = None
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES)
        req = json.loads(raw.decode("utf-8-sig"))
        warning = alert(json.dumps(req, ensure_ascii=False))
        data = execute(req)
        result = {"ok": True, "result": data}
    except InvalidTag:
        result = {"ok": False, "error": "authentication_failed"}
    except (sqlite3.Error, OSError):
        result = {"ok": False, "error": "storage_unavailable"}
    except (ValueError, KeyError, TypeError, OverflowError, RecursionError) as exc:
        code = str(exc) if type(exc) is ValueError else ""
        result = {"ok": False, "error": code if re.fullmatch("[a-z_]+", code) else "invalid_request"}
    if warning:
        result["warning"] = warning
    sys.stdout.buffer.write(encode(result) + b"\n")
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
