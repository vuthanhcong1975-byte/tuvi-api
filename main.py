# main.py
# API: Tử vi Đông – Tây (demo gọn, dễ deploy trên Render)
# - /positions  : Hành tinh & cung Hoàng đạo (Tây)
# - /ziwei      : Thông tin Âm lịch cơ bản + Can–Chi + Giờ Chi (Đông)
# - /synthesis  : Gợi ý giao điểm Đông–Tây
# - /final_reading : Trộn các ý chính thành bản đọc ngắn

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Dict, List
from datetime import datetime, timedelta, timezone

# ===== Western: Skyfield =====
from skyfield.api import load
from skyfield.api import N, W, wgs84  # giữ cho hợp API nếu muốn dùng observer
# Lưu ý: Render sẽ tải bộ ephemeris lần đầu (có thể chậm ~ vài chục MB)
planets = load('de421.bsp')
ts = load.timescale()

# ===== Lunar & Can–Chi =====
# pip install lunardate
from lunardate import LunarDate

app = FastAPI(title="Tử vi Đông – Tây API", version="0.2.0")

# -------------------------------
# Pydantic models
# -------------------------------
class Input(BaseModel):
    date: str = Field(..., example="2011-05-23")       # YYYY-MM-DD (giờ địa phương)
    time: str = Field(..., example="02:00")            # HH:MM (giờ địa phương)
    tz_offset: int = Field(..., example=7)             # múi giờ địa phương (VN=7)
    lat: float = Field(..., example=21.0288)           # vĩ độ
    lon: float = Field(..., example=105.8542)          # kinh độ

# -------------------------------
# Helper: parse local -> UTC
# -------------------------------
def parse_local_to_utc(date_str: str, time_str: str, tz_offset_hours: int) -> datetime:
    try:
        dt_local = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    except ValueError:
        raise HTTPException(status_code=422, detail="Sai định dạng ngày/giờ. Dùng YYYY-MM-DD và HH:MM.")
    # local-naive -> attach tz
    tz = timezone(timedelta(hours=tz_offset_hours))
    dt_local = dt_local.replace(tzinfo=tz)
    # convert to UTC
    dt_utc = dt_local.astimezone(timezone.utc).replace(tzinfo=None)
    return dt_utc

# -------------------------------
# Western zodiac util
# -------------------------------
ZODIAC = [
    "Aries","Taurus","Gemini","Cancer","Leo","Virgo",
    "Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces"
]
def sign_from_longitude(lon_deg: float) -> str:
    idx = int((lon_deg % 360) // 30)
    return ZODIAC[idx]

# -------------------------------
# Can–Chi utilities (đã SỬA CHUẨN)
# -------------------------------
CAN = ["Giáp","Ất","Bính","Đinh","Mậu","Kỷ","Canh","Tân","Nhâm","Quý"]
CHI = ["Tý","Sửu","Dần","Mão","Thìn","Tỵ","Ngọ","Mùi","Thân","Dậu","Tuất","Hợi"]

def can_chi_year(lunar_year: int) -> str:
    # Dùng NĂM ÂM LỊCH: công thức chuẩn
    can = CAN[(lunar_year + 6) % 10]
    chi = CHI[(lunar_year + 8) % 12]
    return f"{can} {chi}"

def gio_chi_from_local_hour(hour: int) -> str:
    # Khung 2h, Tý bắt đầu 23:00–00:59. Quy ước: dùng giờ địa phương "hour" 0..23
    # Map midpoint: 23->Tý, 1->Sửu, 3->Dần,... nên dùng: ((hour + 1) // 2)
    chi_index = ((hour + 1) // 2) % 12
    return CHI[chi_index]

# -------------------------------
# Endpoint: /positions (Western)
# -------------------------------
@app.post("/positions")
def positions(inp: Input):
    try:
        # time
        dt_utc = parse_local_to_utc(inp.date, inp.time, inp.tz_offset)
        t = ts.utc(dt_utc.year, dt_utc.month, dt_utc.day, dt_utc.hour, dt_utc.minute, dt_utc.second)

        # geocentric observer
        earth = planets['earth']

        bodies_map = {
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
        for name, body in bodies_map.items():
            app_obj = earth.at(t).observe(body).apparent()
            # ecliptic longitude (độ)
            # Skyfield: apparent().ecliptic_latlon() → (lon, lat)
            lon, lat = app_obj.ecliptic_latlon()
            lon_deg = float(lon.degrees)
            out[name] = {
                "ecliptic_longitude": round(lon_deg, 4),
                "sign": sign_from_longitude(lon_deg)
            }

        return {
            "ok": True,
            "datetime_utc": dt_utc.strftime("%Y-%m-%dT%H:%M"),
            "data": out
        }
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

# -------------------------------
# Endpoint: /ziwei (Âm lịch + Can–Chi)
# -------------------------------
@app.post("/ziwei")
def ziwei(inp: Input):
    try:
        # Lấy ngày dương tại địa phương
        dt_local = datetime.strptime(f"{inp.date} {inp.time}", "%Y-%m-%d %H:%M")
        # Đổi dương -> âm bằng lunardate (đã tính theo vùng giờ hệ thống; với VN dùng ngày local đã nhập)
        ld = LunarDate.fromSolarDate(dt_local.year, dt_local.month, dt_local.day)
        lunar_year, lunar_month, lunar_day = ld.year, ld.month, ld.day

        nam_can_chi = can_chi_year(lunar_year)
        gio_chi = gio_chi_from_local_hour(dt_local.hour)  # dùng giờ địa phương

        # Demo Mệnh cung (placeholder đơn giản): lấy 12 cung lặp theo giờ
        CUNG12 = ["Mệnh","Phụ Mẫu","Phúc Đức","Điền Trạch","Quan Lộc","Nô Bộc",
                  "Thiên Di","Tật Ách","Tài Bạch","Tử Tức","Phu Thê","Huynh Đệ"]
        menh_idx = ((dt_local.hour + 1) // 2) % 12
        menh_cung = CUNG12[menh_idx]

        # Dựng khung cung (demo)
        cung_list = []
        for i, name in enumerate(CUNG12):
            cung_list.append({
                "name": name,
                "is_menh": (i == menh_idx)
            })

        return {
            "ok": True,
            "lunar": {"year": lunar_year, "month": lunar_month, "day": lunar_day},
            "nam_can_chi": nam_can_chi,     # ví dụ 2011 -> "Tân Mão"
            "gio_chi": gio_chi,
            "menh_cung": menh_cung,
            "cung": cung_list,
            # demo một sao
            "stars_demo": [{"name": "Tử Vi", "cung": menh_cung}],
            "note": "Bản demo; muốn chính xác cần bảng sao & quy tắc đầy đủ."
        }
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

# -------------------------------
# Endpoint: /synthesis (gợi ý giao điểm)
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
            overlaps.append("Tính thực tế, bền bỉ (Thổ) — so chiếu cung Điền Trạch/Quan Lộc trong Tử Vi.")
        if moon_sign in ["Capricorn","Cancer","Scorpio","Pisces"]:
            overlaps.append("Cảm xúc có chiều sâu — xem Phúc Đức/Tật Ách để cân bằng.")
        overlaps.append(f"Trục trọng tâm Tử Vi đang ở {menh} — ưu tiên chủ đề cung này.")

        return {
            "ok": True,
            "western_core": {"sun_sign": sun_sign, "moon_sign": moon_sign},
            "ziwei_core": {"menh_cung": menh, "nam_can_chi": inp.ziwei.nam_can_chi},
            "overlaps_demo": overlaps,
            "summary": " ".join(overlaps) if overlaps else "Cần thêm dữ liệu để tổng hợp."
        }
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))

# -------------------------------
# Endpoint: /final_reading (trộn ý)
# -------------------------------
class FinalInput(BaseModel):
    western_analysis: List[str]
    ziwei_analysis: List[str]

@app.post("/final_reading")
def final_reading(inp: FinalInput):
    # Ưu tiên ý nào TRÙNG hoặc tương thích
    out: List[str] = []
    ws = set(inp.western_analysis)
    zv = set(inp.ziwei_analysis)

    common = [x for x in inp.western_analysis if x in zv]
    if common:
        out.append("Điểm giao nhau: " + "; ".join(common))

    # nếu không trùng, ưu tiên Tử Vi
    unique_zv = [x for x in inp.ziwei_analysis if x not in ws]
    out.extend(unique_zv[:2])

    # bổ sung 1–2 ý từ Tây
    unique_ws = [x for x in inp.western_analysis if x not in zv]
    out.extend(unique_ws[:1])

    return {"final_reading": out if out else ["Cần thêm luận điểm để tổng hợp."]}

# -------------------------------
# Root
# -------------------------------
@app.get("/")
def root():
    return {"ok": True, "service": "tuvi-api", "version": "0.2.0"}
