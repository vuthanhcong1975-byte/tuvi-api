# main.py v0.2.1 – fix: Ziwei accept extra fields, CORS, /health, Can–Chi chuẩn (2011 = Tân Mão)

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Dict, List, Optional
from datetime import datetime, timedelta, timezone

# Western: Skyfield
from skyfield.api import load
planets = load('de421.bsp')
ts = load.timescale()

# Lunar
from lunardate import LunarDate

app = FastAPI(title="Tử vi Đông – Tây API", version="0.2.1")

# ---- CORS (cho Custom GPT gọi API) ----
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # có thể siết domain sau
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------------------
# Models
# -------------------------------
class WesternInput(BaseModel):
    date: str = Field(..., example="2011-05-23")
    time: str = Field(..., example="02:00")
    tz_offset: int = Field(..., example=7)
    lat: Optional[float] = Field(None, example=21.0278)  # optional
    lon: Optional[float] = Field(None, example=105.8342) # optional

class ZiWeiInput(BaseModel):
    date: str = Field(..., example="2011-05-23")
    time: str = Field(..., example="02:00")
    tz_offset: int = Field(..., example=7)
    class Config:
        extra = "ignore"   # <<< BỎ QUA field thừa như lat/lon

class FinalInput(BaseModel):
    western_analysis: List[str]
    ziwei_analysis: List[str]

# -------------------------------
# Helpers
# -------------------------------
def parse_local_to_utc(date_str: str, time_str: str, tz_offset_hours: int) -> datetime:
    try:
        dt_local = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    except ValueError:
        raise HTTPException(status_code=422, detail="Sai định dạng ngày/giờ. Dùng YYYY-MM-DD và HH:MM.")
    tz = timezone(timedelta(hours=tz_offset_hours))
    return dt_local.replace(tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)

ZODIAC = ["Aries","Taurus","Gemini","Cancer","Leo","Virgo","Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces"]
def sign_from_longitude(lon_deg: float) -> str:
    return ZODIAC[int((lon_deg % 360)//30)]

CAN = ["Giáp","Ất","Bính","Đinh","Mậu","Kỷ","Canh","Tân","Nhâm","Quý"]
CHI = ["Tý","Sửu","Dần","Mão","Thìn","Tỵ","Ngọ","Mùi","Thân","Dậu","Tuất","Hợi"]
def can_chi_year(lunar_year: int) -> str:
    return f"{CAN[(lunar_year+6)%10]} {CHI[(lunar_year+8)%12]}"

def gio_chi_from_local_hour(hour: int) -> str:
    return CHI[((hour + 1)//2) % 12]

# -------------------------------
# Western
# -------------------------------
@app.post("/positions")
def positions(inp: WesternInput):
    try:
        dt_utc = parse_local_to_utc(inp.date, inp.time, inp.tz_offset)
        t = ts.utc(dt_utc.year, dt_utc.month, dt_utc.day, dt_utc.hour, dt_utc.minute, dt_utc.second)
        earth = planets['earth']
        bodies = {
            "Sun": planets['sun'],
            "Moon": planets['moon'],
            "Mercury": planets['mercury'],
            "Venus": planets['venus'],
            "Mars": planets['mars'],
            "Jupiter": planets['jupiter barycenter'],
            "Saturn": planets['saturn barycenter'],
            "Uranus": planets['uranus barycenter'],
            "Neptune": planets['neptune barycenter'],
            "Pluto": planets['pluto barycenter'],
        }
        out: Dict[str, Dict] = {}
        for name, body in bodies.items():
            app_obj = earth.at(t).observe(body).apparent()
            lon, lat = app_obj.ecliptic_latlon()
            lon_deg = float(lon.degrees)
            out[name] = {"ecliptic_longitude": round(lon_deg, 4), "sign": sign_from_longitude(lon_deg)}
        return {"ok": True, "datetime_utc": dt_utc.strftime("%Y-%m-%dT%H:%M"), "data": out}
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

# -------------------------------
# Ziwei (Âm lịch + Can–Chi)
# -------------------------------
@app.post("/ziwei")
def ziwei(inp: ZiWeiInput):
    try:
        dt_local = datetime.strptime(f"{inp.date} {inp.time}", "%Y-%m-%d %H:%M")
        ld = LunarDate.fromSolarDate(dt_local.year, dt_local.month, dt_local.day)
        lunar_year, lunar_month, lunar_day = ld.year, ld.month, ld.day

        nam_can_chi = can_chi_year(lunar_year)          # 2011 -> Tân Mão (chuẩn)
        gio_chi = gio_chi_from_local_hour(dt_local.hour)

        CUNG12 = ["Mệnh","Phụ Mẫu","Phúc Đức","Điền Trạch","Quan Lộc","Nô Bộc",
                  "Thiên Di","Tật Ách","Tài Bạch","Tử Tức","Phu Thê","Huynh Đệ"]
        menh_idx = ((dt_local.hour + 1)//2) % 12
        menh_cung = CUNG12[menh_idx]
        cung_list = [{"name": name, "is_menh": (i==menh_idx)} for i, name in enumerate(CUNG12)]

        return {
            "ok": True,
            "lunar": {"year": lunar_year, "month": lunar_month, "day": lunar_day},
            "nam_can_chi": nam_can_chi,
            "gio_chi": gio_chi,
            "menh_cung": menh_cung,
            "cung": cung_list,
            "stars_demo": [{"name": "Tử Vi", "cung": menh_cung}],
            "note": "Demo; muốn chính xác cần bảng sao & quy tắc đầy đủ."
        }
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

# -------------------------------
# Synthesis (demo)
# -------------------------------
class WesternBlock(BaseModel):
    ok: bool
    datetime_utc: str
    data: Dict[str, Dict]

class ZiWeiBlock(BaseModel):
    ok: bool
    lunar: Dict
    nam_can_chi: str
    gio_chi: str
    menh_cung: str
    cung: List[Dict]
    stars_demo: List[Dict] = []
    note: str = ""

class SynthInput(BaseModel):
    western: WesternBlock
    ziwei: ZiWeiBlock

@app.post("/synthesis")
def synthesis(inp: SynthInput):
    try:
        sun_sign = inp.western.data.get("Sun", {}).get("sign")
        moon_sign = inp.western.data.get("Moon", {}).get("sign")
        menh = inp.ziwei.menh_cung
        overlaps = []
        if sun_sign in ["Taurus","Virgo","Capricorn"]:
            overlaps.append("Tính thực tế, bền bỉ (Thổ) — so chiếu Điền Trạch/Quan Lộc.")
        if moon_sign in ["Capricorn","Cancer","Scorpio","Pisces"]:
            overlaps.append("Cảm xúc có chiều sâu — xem Phúc Đức/Tật Ách.")
        overlaps.append(f"Trục ưu tiên: {menh}.")
        return {
            "ok": True,
            "western_core": {"sun_sign": sun_sign, "moon_sign": moon_sign},
            "ziwei_core": {"menh_cung": menh, "nam_can_chi": inp.ziwei.nam_can_chi},
            "overlaps_demo": overlaps,
            "summary": " ".join(overlaps) if overlaps else "Cần thêm dữ liệu."
        }
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

# -------------------------------
# Final Reading
# -------------------------------
@app.post("/final_reading")
def final_reading(inp: FinalInput):
    out: List[str] = []
    ws, zv = set(inp.western_analysis), set(inp.ziwei_analysis)
    common = [x for x in inp.western_analysis if x in zv]
    if common:
        out.append("Điểm giao nhau: " + "; ".join(common))
    out.extend([x for x in inp.ziwei_analysis if x not in ws][:2])  # ưu tiên Ziwei
    out.extend([x for x in inp.western_analysis if x not in zv][:1]) # bổ sung 1 ý Tây
    return {"final_reading": out or ["Cần thêm luận điểm để tổng hợp."]}

# -------------------------------
# Health check
# -------------------------------
@app.get("/health")
def health():
    return {"ok": True, "service": "tuvi-api", "version": "0.2.1"}
