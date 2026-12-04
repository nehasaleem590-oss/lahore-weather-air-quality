import asyncio
import httpx
from fastapi import FastAPI
from pydantic import BaseModel
import joblib, pandas as pd, sqlite3
from datetime import datetime

app = FastAPI()
model = joblib.load("aqi_model_24h.pkl")
feats = joblib.load("features.pkl")
DB = "predictions.db"

def init_db():
    con = sqlite3.connect(DB)
    con.execute("""CREATE TABLE IF NOT EXISTS predictions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT, hour INTEGER, pm2_5 REAL, pm10 REAL,
        aqi_lag1 REAL, aqi_lag24 REAL, predicted_aqi REAL)""")
    con.commit()
    con.close()

init_db()

class Data(BaseModel):
    hour: int
    pm2_5: float
    pm10: float
    aqi_lag1: float
    aqi_lag24: float

@app.post("/predict")
def predict(d: Data):
    X = pd.DataFrame([d.model_dump()])[feats]
    pred = float(model.predict(X)[0])
    con = sqlite3.connect(DB)
    con.execute(
        "INSERT INTO predictions (created_at, hour, pm2_5, pm10, aqi_lag1, aqi_lag24, predicted_aqi) VALUES (?,?,?,?,?,?,?)",
        (datetime.now().isoformat(timespec="seconds"), d.hour, d.pm2_5, d.pm10, d.aqi_lag1, d.aqi_lag24, pred),
    )
    con.commit()
    con.close()
    return {"aqi_24h_later": pred}

@app.get("/history")
def history(limit: int = 20):
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT * FROM predictions ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    con.close()
    return [dict(r) for r in rows]
@app.get("/predict-live")
async def predict_live():
    url = "https://air-quality-api.open-meteo.com/v1/air-quality"
    params = {"latitude": 31.5497, "longitude": 74.3436,
              "hourly": "pm10,pm2_5,us_aqi",
              "past_days": 3, "forecast_days": 1,
              "timezone": "Asia/Karachi"}
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(url, params=params)

    df = pd.DataFrame(r.json()["hourly"])
    df["time"] = pd.to_datetime(df["time"])
    now = pd.Timestamp.now(tz="Asia/Karachi").tz_localize(None)
    df = df[df["time"] <= now].reset_index(drop=True)

    df["hour"] = df["time"].dt.hour
    df["aqi_lag1"] = df["us_aqi"].shift(1)
    df["aqi_lag24"] = df["us_aqi"].shift(24)

    ok = df.dropna(subset=feats)
    if ok.empty:
        return {"error": "Taaza data abhi available nahi hai"}

    last = ok.iloc[[-1]]
    pred = float(model.predict(last[feats])[0])
    return {
        "based_on_time": str(last["time"].iloc[0]),
        "aqi_now": float(last["us_aqi"].iloc[0]),
        "aqi_24h_later": pred,
    }
    import asyncio
import httpx

CITIES = {
    "Lahore": (31.55, 74.34),
    "Karachi": (24.86, 67.01),
    "Islamabad": (33.68, 73.05),
}


async def _city_aqi(client, name, lat, lon):
    r = await client.get(
        "https://air-quality-api.open-meteo.com/v1/air-quality",
        params={"latitude": lat, "longitude": lon, "current": "us_aqi"},
    )
    return name, r.json()["current"]["us_aqi"]


@app.get("/cities")
async def cities():
    async with httpx.AsyncClient(timeout=20) as client:
        results = await asyncio.gather(
            *[_city_aqi(client, n, la, lo) for n, (la, lo) in CITIES.items()]
        )
    return dict(results)