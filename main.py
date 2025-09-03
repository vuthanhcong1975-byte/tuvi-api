from fastapi import FastAPI
from pydantic import BaseModel
from typing import List

app = FastAPI()

# ----------------------------
# Input models
# ----------------------------
class BirthInfo(BaseModel):
    date: str
    time: str
    tz_offset: int
    lat: float = None
    lon: float = None

class SynthesisInput(BaseModel):
    western: dict
    ziwei: dict

class FinalReadingInput(BaseModel):
    western_analysis: List[str]
    ziwei_analysis: List[str]


# ----------------------------
# Demo endpoints
# ----------------------------

@app.post("/positions")
def get_positions(info: BirthInfo):
    """Tính toán lá số Tây phương (demo)."""
    return {
        "ok": True,
        "datetime_utc": f"{info.date}T{info.time}",
        "data": {
            "Sun": {"ecliptic_longitude": 158.6, "sign": "Virgo"},
            "Moon": {"ecliptic_longitude": 292.4, "sign": "Capricorn"}
        }
    }


@app.post("/ziwei")
def get_ziwei(info: BirthInfo):
    """Tính toán lá số Tử Vi (demo)."""
    return {
        "ok": True,
        "lunar": {"year": 1990, "month": 7, "day": 13},
        "nam_can_chi": "Canh Ngọ",
        "gio_chi": "Ngọ",
        "menh_cung": "Phụ Mẫu",
        "cung": [
            {"name": "Mệnh", "is_menh": False},
            {"name": "Phụ Mẫu", "is_menh": True}
        ],
        "stars_demo": [{"name": "Tử Vi", "cung": "Phụ Mẫu"}],
        "note": "Bản demo học tập; muốn chính xác cần bổ sung bảng sao & quy tắc đầy đủ."
    }


@app.post("/synthesis")
def synthesis(data: SynthesisInput):
    """So sánh Tây + Đông, tìm điểm chung."""
    return {
        "ok": True,
        "western_core": {"sun_sign": "Virgo", "moon_sign": "Capricorn"},
        "ziwei_core": {"menh_cung": "Phụ Mẫu"},
        "overlaps_demo": [
            "Tính ổn định, thực tế (Sun Virgo – Thổ) → xem Điền Trạch / Quan Lộc trong Tử Vi."
        ],
        "summary": "Tính ổn định, thực tế (Sun Virgo – Thổ) → xem Điền Trạch / Quan Lộc trong Tử Vi.",
        "note": "Logic demo; hãy mở rộng mapping để có bản đọc chi tiết."
    }


@app.post("/final_reading")
def final_reading(data: FinalReadingInput):
    """Kết luận cuối, ưu tiên Tử Vi nếu khác nhau."""
    combined = []

    # 1. Các điểm trùng
    for w in data.western_analysis:
        if w in data.ziwei_analysis:
            combined.append(f"{w} (trùng)")

    # 2. Các điểm riêng của Ziwei (ưu tiên)
    for z in data.ziwei_analysis:
        if z not in data.western_analysis:
            combined.append(f"{z} (ưu tiên Tử Vi)")

    # 3. Các điểm riêng của Tây phương (nếu muốn vẫn giữ)
    for w in data.western_analysis:
        if w not in data.ziwei_analysis:
            combined.append(w)

    return {"final_reading": combined}
