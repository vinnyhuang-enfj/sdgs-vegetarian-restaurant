"""Vercel 進入點（pyproject.toml 的 [tool.vercel] entrypoint = "main:app"）。本機執行：python main.py"""
from app.main import app

if __name__ == "__main__":
    import uvicorn

    print("蔬食餐廳情報站 http://localhost:8010")
    uvicorn.run("app.main:app", host="0.0.0.0", port=8010, reload=True)
