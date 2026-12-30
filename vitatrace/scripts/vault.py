"""私密存储层。磁盘 SQLite 只接触密文，业务表只在内存打开。"""
import hashlib
import hmac
import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

NONCE_BYTES = 12
VERSION = 4
MIGRATIONS = (
    (
        "CREATE TABLE settings(data TEXT NOT NULL)",
        """CREATE TABLE facts(id INTEGER PRIMARY KEY AUTOINCREMENT,
        kind TEXT NOT NULL,value TEXT NOT NULL,source TEXT NOT NULL,
        evidence TEXT NOT NULL,day TEXT,created TEXT NOT NULL,
        parent INTEGER REFERENCES facts(id) ON DELETE CASCADE,
        state TEXT,level INTEGER CHECK(level BETWEEN 0 AND 10),edited TEXT)""",
        "CREATE TABLE events(id TEXT PRIMARY KEY,digest TEXT NOT NULL)",
    ),
    ("CREATE TABLE prompts(day TEXT PRIMARY KEY,issued TEXT NOT NULL,target INTEGER)",),
    ("ALTER TABLE facts ADD COLUMN occurred TEXT",),
    ("""CREATE TABLE lifestyle(id INTEGER PRIMARY KEY AUTOINCREMENT,
         field TEXT NOT NULL,value TEXT NOT NULL,evidence TEXT NOT NULL,
         day TEXT NOT NULL,created TEXT NOT NULL,source TEXT NOT NULL)""",
     "CREATE INDEX lifestyle_field_day ON lifestyle(field,day,id)"),
)


def require(condition, code="invalid_request"):
    """检查输入或业务条件，不满足时以固定错误码拒绝。"""
    if not condition:
        raise ValueError(code)


def encode(data):
    """将可序列化请求转为稳定字节，用于签名与持久化。"""
    return json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()


def signature(key, data):
    """用宿主密钥为指定上下文生成不可逆标识。"""
    return hmac.new(key, encode(data), hashlib.sha256).hexdigest()


def migrate(db):
    """逐版升级已认证的内存库，检查完整性，异常时外层不提交。"""
    db.execute("PRAGMA temp_store=MEMORY")
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA secure_delete=ON")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    require(version <= VERSION, "unsupported_schema")
    for index in range(version, VERSION):
        for sql in MIGRATIONS[index]:
            db.execute(sql)
        db.execute(f"PRAGMA user_version={index + 1}")
    require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "corrupt")
    require(not db.execute("PRAGMA foreign_key_check").fetchall(), "corrupt")
    db.row_factory = sqlite3.Row


def directory():
    """返回宿主专用目录，拒绝相对路径、项目目录、网络共享及宽权限 Unix 目录。"""
    path = Path(os.environ["VITATRACE_HOME"])
    require(path.is_absolute() and not path.is_symlink(), "private_directory_required")
    path = path.resolve(strict=True)
    require(path.is_dir() and not str(path).startswith("\\\\"), "private_directory_required")
    require(not path.is_relative_to(Path(__file__).resolve().parents[1]), "unsafe_path")
    require(not any((p / ".git").exists() for p in (path, *path.parents)), "unsafe_path")
    if os.name == "posix":
        require(path.stat().st_uid == os.getuid() and not path.stat().st_mode & 0o077, "permissions")
    return path


def transact(request, handler, now):
    """按档案串行执行处理函数，返回业务结果。失败时丢弃内存修改及磁盘事务。"""
    op = request["op"]
    profile = request["profile"]
    require(re.fullmatch("[a-z0-9_-]{1,48}", profile), "invalid_profile")
    key = bytes.fromhex(os.environ["VITATRACE_KEY"])
    require(len(key) == 32, "key_required")
    label = hashlib.sha256(("vitatrace:" + profile).encode()).hexdigest()
    file = directory() / (label + ".sqlite")
    require(not file.is_symlink(), "unsafe_path")
    if op in ("init", "restore"):
        require(request.get("consent") is True, "consent_required")
    elif not file.exists():
        if op == "status":
            return {"stage": "new"}
        raise ValueError("initialize_first")
    cipher = AESGCM(key)
    with closing(sqlite3.connect(file)) as disk, disk, closing(sqlite3.connect(":memory:")) as db:
        disk.execute("PRAGMA secure_delete=ON")
        disk.execute("BEGIN IMMEDIATE")
        disk.execute("CREATE TABLE IF NOT EXISTS vault(id INTEGER PRIMARY KEY CHECK(id=1), body BLOB)")
        row = disk.execute("SELECT body FROM vault WHERE id=1").fetchone()
        if op == "restore":
            require(not row and request.get("confirm") is True, "restore_empty_only")
            token = request["backup"]
            require(re.fullmatch("[0-9a-f]{32}", token))
            backup = file.with_name(token + ".vt")
            require(not backup.is_symlink(), "unsafe_path")
            blob = backup.read_bytes()
        elif row:
            blob = row[0]
        elif op == "status":
            return {"stage": "new"}
        else:
            require(op == "init", "initialize_first")
            blob = None
        if blob:
            db.deserialize(cipher.decrypt(blob[:NONCE_BYTES], blob[NONCE_BYTES:], label.encode()))
        elif op != "init":
            raise ValueError("corrupt")
        migrate(db)
        if op == "backup":
            require(request.get("confirm") is True, "confirmation_required")
            token = os.urandom(16).hex()
            with file.with_name(token + ".vt").open("xb") as stream:
                stream.write(blob)
                stream.flush()
                os.fsync(stream.fileno())
            return {"backup": token}
        if op == "erase":
            require(request.get("confirm") == profile, "confirmation_required")
            disk.execute("DELETE FROM vault")
            return {"erased": True, "backups_retained": True}

        event = request.get("event")
        # 定时器按本地日去重，不接受宿主重放缓存的问询内容。
        mutation = op not in {"status", "preview", "report", "export", "list", "tick", "restore", "lifestyle_get"}
        if mutation:
            require(isinstance(event, str) and re.fullmatch("[a-zA-Z0-9_.:-]{1,128}", event), "event_required")
            digest = signature(key, ["event", request])
            old = db.execute("SELECT digest FROM events WHERE id=?", (event,)).fetchone()
            if old:
                require(old[0] == digest, "event_conflict")
                return {"duplicate": True}
            db.execute("INSERT INTO events VALUES(?,?)", (event, digest))
        result = handler(db, request, now, key)
        if mutation or op == "restore" or (op == "tick" and result.get("deliver")):
            db.commit()
            nonce = os.urandom(NONCE_BYTES)
            encrypted = nonce + cipher.encrypt(nonce, db.serialize(), label.encode())
            disk.execute("INSERT OR REPLACE INTO vault VALUES(1,?)", (encrypted,))
        return result
