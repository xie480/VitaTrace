"""以独立加密表保存本人确认的长期生活习惯；偶发行为不进入画像。"""
from records import clean, day_of
from vault import require

FIELDS = {
    "diet_preferences": ("饮食", "口味与常吃食物"),
    "meal_pattern": ("饮食", "三餐规律"),
    "water_intake": ("饮食", "饮水量"),
    "takeout_frequency": ("饮食", "外卖频率"),
    "food_restrictions": ("饮食", "饮食禁忌"),
    "exercise_types": ("运动", "运动类型"),
    "exercise_frequency": ("运动", "运动频率"),
    "exercise_duration": ("运动", "运动时长"),
    "exercise_intensity": ("运动", "运动强度"),
    "sleep_bedtime": ("作息", "入睡时间"),
    "sleep_wake_time": ("作息", "起床时间"),
    "sleep_duration": ("作息", "睡眠时长"),
    "late_night_frequency": ("作息", "熬夜频率"),
    "sitting_time": ("日常状态", "久坐时间"),
    "study_stress": ("日常状态", "学习或工作压力"),
    "outdoor_activity": ("日常状态", "户外活动"),
}


def listing(db, end, include_history=False):
    """截至指定日期取每个字段最新确认值；不知道保持缺失，不推断。"""
    require(type(include_history) is bool)
    rows = [dict(row) for row in db.execute(
        "SELECT id,field,value,evidence,day,created,source FROM lifestyle "
        "WHERE day<=? ORDER BY day DESC,id DESC", (end,))]
    current = {}
    for row in rows:
        current.setdefault(row["field"], row)
    result = {
        "as_of": end,
        "current": [dict(current[key], category=group, label=label)
                    for key, (group, label) in FIELDS.items() if key in current],
        "missing": [{"field": key, "category": group, "label": label}
                    for key, (group, label) in FIELDS.items() if key not in current],
    }
    if include_history:
        result["history"] = rows
    return result


def set_profile(db, req, today, stamp):
    """仅保存明确确认的长期习惯，单批校验后原子写入。"""
    require(req.get("confirm") is True, "confirmation_required")
    items = req["items"]
    require(isinstance(items, list) and 0 < len(items) <= len(FIELDS))
    prepared = []
    seen = set()
    for item in items:
        require(type(item) is dict and {"field", "value"} <= item.keys() <=
                {"field", "value", "day", "evidence"})
        field = item["field"]
        require(isinstance(field, str) and field in FIELDS and field not in seen)
        seen.add(field)
        value = clean(item["value"])
        evidence = clean(item.get("evidence", value))
        day = day_of(item.get("day", today.isoformat()), today)
        prepared.append((field, value, evidence, day))
    saved = []
    unchanged = []
    for field, value, evidence, day in prepared:
        old = db.execute("SELECT id,value FROM lifestyle WHERE field=? AND day=? "
                         "ORDER BY id DESC LIMIT 1", (field, day)).fetchone()
        if old and old["value"] == value:
            unchanged.append(field)
            continue
        row = db.execute("INSERT INTO lifestyle(field,value,evidence,day,created,source) "
                         "VALUES(?,?,?,?,?,'self')", (field, value, evidence, day, stamp))
        saved.append({"field": field, "id": row.lastrowid})
    return {"saved": saved, "unchanged": unchanged}


def delete_field(db, req):
    """用户确认后只删除指定字段的全部历史；其他健康记录保持不变。"""
    require(req.get("confirm") is True, "confirmation_required")
    field = req["field"]
    require(isinstance(field, str) and field in FIELDS)
    cursor = db.execute("DELETE FROM lifestyle WHERE field=?", (field,))
    return {"field": field, "deleted": cursor.rowcount}
