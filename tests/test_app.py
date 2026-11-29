"""蔬食餐廳情報站（唯讀）：查詢 API、Turso 讀取與頁面。"""
import io
import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import db
from app.main import app

GUIDE = [  # star, name, category, city, district, address, phone, description, year, url
    (3, "foldie 蔬食餐酒館", "餐酒館", "台北市", "大安區", "台北市大安區忠孝東路四段205巷7弄11號", "02-8773-6020", "把蔬食作為一種菜系選擇", 2025, "https://ipuregreen.org/veg/?p=4268"),
    (2, "斐得蔬食Verdure", "義式／西式料理", "台中市", "西區", "台中市西區美村路一段488號", "04-2375-1239", "打破傳統蔬食觀念", 2025, "https://ipuregreen.org/veg/?p=4356"),
    (1, "Chao・炒炒蔬食熱炒", "台式熱炒", "台北市", "大安區", "台北市大安區大安路一段52巷21號", "02-2775-3005", "創作多元亞洲菜系", 2025, "https://ipuregreen.org/veg/?p=600"),
    (1, "原蔬生活", "綜合蔬食", "台北市", "", "台北市仁愛路四段408巷21號1樓", "02-27003868", "呈現食物自然的新鮮美味", 2025, "https://ipuregreen.org/veg/?p=4348"),
]
TAIWAN = [  # name, category, city, district, address, phone, description, website
    ("極樂寺滴水坊", "全素、奶蛋素", "基隆市", "信義區", "基隆市信義區信二路270號", "02-2423-1141-8#505", "消費：約 NT$100 元｜營業時間：07:00~21:30，週一休", "https://www.fgsthouse.com.tw"),
    ("SU 蔬食料理", "全素、奶蛋素", "台北市", "北投區", "臺北市北投區光明路228號", "02-2894-6428", "交通：捷運新北投站徒步4分", "https://www.su-veges.com"),
    ("毫光回田蔬苑", "全素", "台北市", "士林區", "臺北市士林區中正路357號", "02-2883-2168", "交通：捷運士林站徒步7分", ""),
]


def build_db(path):
    conn = sqlite3.connect(path)
    conn.execute("""CREATE TABLE veg_restaurants (id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER, star INTEGER,
        name TEXT, category TEXT, city TEXT, district TEXT, address TEXT, phone TEXT, description TEXT,
        evaluation_year INTEGER, url TEXT)""")
    conn.executemany("""INSERT INTO veg_restaurants (star, name, category, city, district, address, phone, description,
        evaluation_year, url) VALUES (?,?,?,?,?,?,?,?,?,?)""", GUIDE)
    conn.execute("""CREATE TABLE veg_taiwan_restaurants (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, category TEXT,
        city TEXT, district TEXT, address TEXT, phone TEXT, description TEXT, website TEXT)""")
    conn.executemany("""INSERT INTO veg_taiwan_restaurants (name, category, city, district, address, phone, description, website)
        VALUES (?,?,?,?,?,?,?,?)""", TAIWAN)
    conn.commit()
    conn.close()


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.temp.name, "veg.db")
        build_db(self.path)
        self.env = patch.dict(os.environ, {"VEG_SQLITE_PATH": self.path})
        self.env.start()
        self.client = TestClient(app)

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def get(self, tab, **params):
        response = self.client.get(f"/api/{tab}", params=params)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_guide(self):
        data = self.get("guide")
        self.assertEqual((data["total"], data["all_total"]), (4, 4))
        self.assertEqual([i["star"] for i in data["items"]], [3, 2, 1, 1])
        o = data["options"]
        self.assertEqual(o["stars"], [3, 2, 1])
        self.assertEqual(o["category_counts"]["餐酒館"], 1)
        self.assertEqual(o["districts"]["台北市"], ["大安區"])
        self.assertEqual([i["name"] for i in self.get("guide", star=1, city="台北市", district="大安區")["items"]],
                         ["Chao・炒炒蔬食熱炒"])
        self.assertEqual(self.get("guide", phone="0287736020")["total"], 1)
        self.assertEqual(self.get("guide", category="義式／西式料理", evaluation_year=2025)["total"], 1)
        self.assertEqual(self.get("guide", address="臺北市仁愛路", description="新鮮")["total"], 1)
        self.assertEqual(self.client.get("/api/guide", params={"star": "x"}).status_code, 400)

    def test_taiwan(self):
        data = self.get("taiwan")
        self.assertEqual(data["options"]["categories"], ["全素、奶蛋素", "全素"])
        self.assertEqual(data["options"]["category_counts"], {"全素、奶蛋素": 2, "全素": 1})
        self.assertEqual(self.get("taiwan", category="全素")["total"], 1)
        self.assertEqual(self.get("taiwan", address="台北市北投區")["total"], 1)  # 臺／台 都查得到
        self.assertEqual(self.get("taiwan", description="週一休", name="極樂")["total"], 1)
        self.assertEqual(self.get("taiwan", page=2, page_size=2)["items"][0]["name"], "極樂寺滴水坊")

    def test_read_only_and_page(self):
        self.assertEqual(self.client.post("/api/guide").status_code, 405)
        self.assertEqual(self.client.post("/api/admin/veg-restaurants/sync").status_code, 404)
        page = self.client.get("/").text
        self.assertIn("蔬食餐廳情報站", page)
        self.assertNotIn("批次下載", page)
        self.assertNotIn("更新日期", page)
        self.assertEqual(self.client.get("/healthz").json(), {"status": "ok"})
        with self.assertRaises(db.DatabaseError):
            db.query("DELETE FROM veg_restaurants")

    def test_empty_database(self):
        empty = os.path.join(self.temp.name, "empty.db")
        sqlite3.connect(empty).close()
        with patch.dict(os.environ, {"VEG_SQLITE_PATH": empty}):
            self.assertEqual(self.get("taiwan")["all_total"], 0)


class TursoTests(unittest.TestCase):
    def test_turso_pipeline(self):
        sent = {}

        class Response(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        def fake_urlopen(request, timeout=None):
            sent["url"], sent["auth"] = request.full_url, request.get_header("Authorization")
            sent["body"] = json.loads(request.data)
            payload = {"results": [{"type": "ok", "response": {"type": "execute", "result": {
                "cols": [{"name": "star"}, {"name": "name"}, {"name": "lat"}, {"name": "memo"}],
                "rows": [[{"type": "integer", "value": "3"}, {"type": "text", "value": "祥和"},
                          {"type": "float", "value": 25.1}, {"type": "null"}]]}}}, {"type": "ok"}]}
            return Response(json.dumps(payload).encode())

        env = {"TURSO_DATABASE_URL": "libsql://veg-x.turso.io", "TURSO_AUTH_TOKEN": "tok", "VEG_SQLITE_PATH": ""}
        with patch.dict(os.environ, env), patch.object(db.urllib.request, "urlopen", fake_urlopen):
            rows = db.query("SELECT star, name FROM veg_restaurants WHERE star = ? AND name LIKE ?", (3, "%祥%"))
        self.assertEqual(rows, [{"star": 3, "name": "祥和", "lat": 25.1, "memo": None}])
        self.assertEqual((sent["url"], sent["auth"]), ("https://veg-x.turso.io/v2/pipeline", "Bearer tok"))
        self.assertEqual(sent["body"]["requests"][0]["stmt"]["args"],
                         [{"type": "integer", "value": "3"}, {"type": "text", "value": "%祥%"}])


if __name__ == "__main__":
    unittest.main()
