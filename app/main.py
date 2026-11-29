"""蔬食餐廳情報站（智慧工具箱）：唯讀查詢網站。

［綠．蔬食評鑑餐廳］資料表 veg_restaurants（綠・蔬食評鑑指南 2025 年度評鑑餐廳）
［全台蔬食餐廳］    資料表 veg_taiwan_restaurants（交通部觀光署「蔬食餐廳」開放資料）
兩個資料表都由佛光永續學院後台［蔬食餐廳情報站］的「批次下載」更新；本網站不提供下載與更新。
"""
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.db import DatabaseError, query

STATIC = Path(__file__).resolve().parent.parent / "static"
app = FastAPI(title="蔬食餐廳情報站", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

STAR_LABELS = {3: "三星", 2: "二星", 1: "一星"}
GUIDE_FIELDS = ("star", "name", "category", "city", "district", "address", "phone", "description", "evaluation_year", "url")
TAIWAN_FIELDS = ("name", "category", "city", "district", "address", "phone", "description", "website")


def clean(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()[:100]


def page_args(request):
    try:
        page = max(1, int(request.query_params.get("page", 1)))
        size = min(100, max(1, int(request.query_params.get("page_size", 50))))
    except ValueError:
        raise HTTPException(400, "頁碼格式不正確")
    return page, size


def text_filters(filters, where, params, phone_key="phone"):
    for key in ("name", "address", "phone", "description"):
        value = clean(filters.get(key))
        if not value:
            continue
        if key == phone_key:
            where.append("REPLACE(REPLACE(phone, '-', ''), ' ', '') LIKE ?")
            params.append("%" + re.sub(r"[\s\-]", "", value) + "%")
        elif key == "address":
            where.append("(address LIKE ? OR address LIKE ? OR address LIKE ?)")
            params += [f"%{value}%", f"%{value.replace('台', '臺')}%", f"%{value.replace('臺', '台')}%"]
        else:
            where.append(f"{key} LIKE ?")
            params.append(f"%{value}%")


def counted(values):
    counts = {}
    for value in values:
        if value:
            counts[value] = counts.get(value, 0) + 1
    return sorted(counts, key=lambda v: (-counts[v], str(v))), counts


def districts_of(rows):
    result = {}
    for row in rows:
        if row["city"] and row["district"]:
            result.setdefault(row["city"], set()).add(row["district"])
    return {city: sorted(values) for city, values in sorted(result.items())}


def run_list(table, fields, where, params, order, page, size):
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    total = query(f"SELECT COUNT(*) AS n FROM {table}{clause}", tuple(params))
    rows = query(f"SELECT {', '.join(fields)} FROM {table}{clause} ORDER BY {order} LIMIT ? OFFSET ?",
                 tuple(params) + (size, (page - 1) * size))
    return (total[0]["n"] if total else 0), rows


@app.exception_handler(DatabaseError)
def database_error(request, error):
    return JSONResponse({"detail": str(error)}, status_code=503)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/api/guide")
def guide(request: Request):
    """綠．蔬食評鑑餐廳：星級、店名、類別、縣市、地區、地址、電話、簡介、評鑑年度 複合查詢。"""
    f = request.query_params
    page, size = page_args(request)
    where, params = [], []
    for key in ("star", "evaluation_year"):
        value = clean(f.get(key))
        if value:
            if not value.isdigit():
                raise HTTPException(400, "星級或評鑑年度格式不正確")
            where.append(f"{key} = ?")
            params.append(int(value))
    for key in ("category", "city", "district"):
        value = clean(f.get(key))
        if value:
            where.append(f"{key} = ?")
            params.append(value)
    text_filters(f, where, params)
    total, items = run_list("veg_restaurants", GUIDE_FIELDS, where, params,
                            "star DESC, city ASC, district ASC, name ASC, id ASC", page, size)
    every = query("SELECT star, category, city, district, evaluation_year FROM veg_restaurants")
    categories, counts = counted(r["category"] for r in every)
    return {"total": total, "all_total": len(every), "page": page, "page_size": size, "items": items,
            "options": {"stars": sorted({r["star"] for r in every}, reverse=True), "star_labels": STAR_LABELS,
                        "categories": categories, "category_counts": counts,
                        "cities": sorted({r["city"] for r in every if r["city"]}), "districts": districts_of(every),
                        "years": sorted({r["evaluation_year"] for r in every if r["evaluation_year"]}, reverse=True)}}


@app.get("/api/taiwan")
def taiwan(request: Request):
    """全台蔬食餐廳：店名、類別、縣市、地區、地址、電話、簡介 複合查詢。"""
    f = request.query_params
    page, size = page_args(request)
    where, params = [], []
    for key in ("category", "city", "district"):
        value = clean(f.get(key))
        if value:
            where.append(f"{key} = ?")
            params.append(value)
    text_filters(f, where, params)
    total, items = run_list("veg_taiwan_restaurants", TAIWAN_FIELDS, where, params,
                            "city ASC, district ASC, name ASC, id ASC", page, size)
    every = query("SELECT category, city, district FROM veg_taiwan_restaurants")
    categories, counts = counted(r["category"] for r in every)
    return {"total": total, "all_total": len(every), "page": page, "page_size": size, "items": items,
            "options": {"categories": categories, "category_counts": counts,
                        "cities": sorted({r["city"] for r in every if r["city"]}), "districts": districts_of(every)}}
