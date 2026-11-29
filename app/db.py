"""唯讀資料庫連線：sdgs-vegetarian-restaurant 的 Turso 資料庫。

連線設定（依序）：
1. 環境變數 TURSO_DATABASE_URL / TURSO_AUTH_TOKEN（Vercel 由部署程式設定）
2. 本機開發：讀取 ../deploy/ipuregreen-demo.env 的
   sdgs-vegetarian-restaurant_TURSO_AUTH_URL / sdgs-vegetarian-restaurant_TURSO_AUTH_TOKEN
3. 測試：環境變數 VEG_SQLITE_PATH 指向本機 SQLite 檔
資料由佛光永續學院後台［蔬食餐廳情報站］的「批次下載」寫入；這個網站只讀取、不修改。
"""
import json
import os
import sqlite3
import urllib.error
import urllib.request
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[2] / "deploy" / "ipuregreen-demo.env"
ENV_KEYS = {"TURSO_DATABASE_URL": "sdgs-vegetarian-restaurant_TURSO_AUTH_URL",
            "TURSO_AUTH_TOKEN": "sdgs-vegetarian-restaurant_TURSO_AUTH_TOKEN"}


class DatabaseError(Exception):
    pass


def _local_settings():
    if os.getenv("VERCEL") or not ENV_FILE.exists():
        return {}
    values = {}
    for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith(("#", "[")):
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    return {var: values.get(key, "") for var, key in ENV_KEYS.items()}


def settings():
    url, token = os.getenv("TURSO_DATABASE_URL", "").strip(), os.getenv("TURSO_AUTH_TOKEN", "").strip()
    if not (url and token):
        local = _local_settings()
        url, token = local.get("TURSO_DATABASE_URL", ""), local.get("TURSO_AUTH_TOKEN", "")
    return url, token


def _arg(value):
    if value is None:
        return {"type": "null"}
    if isinstance(value, bool):
        value = int(value)
    if isinstance(value, int):
        return {"type": "integer", "value": str(value)}
    if isinstance(value, float):
        return {"type": "float", "value": value}
    return {"type": "text", "value": str(value)}


def _value(cell):
    kind = cell.get("type")
    if kind == "null":
        return None
    if kind == "integer":
        return int(cell["value"])
    if kind == "float":
        return float(cell["value"])
    return cell.get("value")


def query(sql, params=()):
    """執行一個 SELECT，回傳 list[dict]。只允許讀取。"""
    if not sql.lstrip().upper().startswith("SELECT"):
        raise DatabaseError("這個網站只能讀取資料")
    sqlite_path = os.getenv("VEG_SQLITE_PATH")
    if sqlite_path:
        conn = sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            return [dict(row) for row in conn.execute(sql, params).fetchall()]
        except sqlite3.OperationalError as error:
            if "no such table" in str(error):
                return []
            raise
        finally:
            conn.close()
    url, token = settings()
    if not (url and token):
        raise DatabaseError("尚未設定蔬食餐廳資料庫連線")
    base = url.replace("libsql://", "https://").rstrip("/")
    body = json.dumps({"requests": [{"type": "execute", "stmt": {"sql": sql, "args": [_arg(p) for p in params]}},
                                    {"type": "close"}]}).encode("utf-8")
    request = urllib.request.Request(base + "/v2/pipeline", data=body, method="POST",
                                     headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))["results"][0]
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as error:
        raise DatabaseError(f"無法讀取蔬食餐廳資料（{type(error).__name__}）")
    if result.get("type") == "error":
        if "no such table" in (result.get("error", {}).get("message") or ""):
            return []  # 後台尚未批次下載
        raise DatabaseError("蔬食餐廳資料查詢失敗")
    data = result["response"]["result"]
    names = [c.get("name") for c in data["cols"]]
    return [{name: _value(cell) for name, cell in zip(names, row)} for row in data["rows"]]
