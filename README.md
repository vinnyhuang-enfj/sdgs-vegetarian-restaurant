# 蔬食餐廳情報站（sdgs-vegetarian-restaurant）

佛光永續學院「智慧工具箱」的蔬食餐廳查詢網站（唯讀）。

- **綠．蔬食評鑑餐廳**：《綠．蔬食評鑑指南》2025 年度評鑑餐廳，可依星級、店名、類別、縣市、地區、地址、電話、簡介、評鑑年度複合查詢。
- **全台蔬食餐廳**：交通部觀光署「蔬食餐廳」開放資料，可依店名、類別、縣市、地區、地址、電話、簡介複合查詢。

資料由佛光永續學院後台［蔬食餐廳情報站］的「批次下載」寫入 `sdgs-vegetarian-restaurant` Turso 資料庫；
本網站只讀取，不提供批次下載與更新日期。

## 結構

| 路徑 | 說明 |
| --- | --- |
| `main.py` | Vercel 進入點（FastAPI） |
| `app/main.py` | 頁面與查詢 API：`GET /api/guide`、`GET /api/taiwan`、`GET /healthz` |
| `app/db.py` | 唯讀 Turso 連線（只允許 SELECT） |
| `static/` | 頁面、樣式與前端程式 |
| `tests/` | 測試（`python -m pytest tests`） |

## 設定

Vercel 環境變數由部署程式從 `deploy/ipuregreen-demo.env` 帶入，請勿把金鑰寫進程式或上傳 GitHub：

- `TURSO_DATABASE_URL` ← `sdgs-vegetarian-restaurant_TURSO_AUTH_URL`
- `TURSO_AUTH_TOKEN` ← `sdgs-vegetarian-restaurant_TURSO_AUTH_TOKEN`

本機執行 `python main.py`（http://localhost:8010）會自動讀取上述 env 檔。

在平台中由 `https://sdgs-action-platform-demo.vercel.app/tools/veg` 嵌入。
