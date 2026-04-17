"""
main.py - Entry point aplikasi FastAPI untuk sistem rekomendasi skincare berbasis AI.
Mengonfigurasi middleware CORS, menginisialisasi database, dan mendaftarkan semua router.
"""

import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from database import engine, get_db
from models import Base
from schemas import UserQuestionnaire, AnalysisResponse
from logic import generate_recommendation
from vision import run_yolo_inference

# --- Konfigurasi Logger ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


# --- Lifespan: inisialisasi & cleanup sumber daya ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Membuat tabel database saat startup jika belum ada."""
    logger.info("Menginisialisasi database...")
    Base.metadata.create_all(bind=engine)
    logger.info("Database siap.")
    yield
    logger.info("Aplikasi shutdown.")


# --- Instansiasi Aplikasi FastAPI ---
app = FastAPI(
    title="SkinSight AI API",
    description="Backend sistem rekomendasi skincare berbasis Computer Vision (YOLOv8) dan analisis kuesioner.",
    version="1.0.0",
    lifespan=lifespan,
)

# --- Konfigurasi CORS ---
# Izinkan akses dari frontend berbasis JS/Tailwind yang berjalan di port berbeda.
# Untuk production, ganti "*" dengan domain spesifik frontend.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # Ganti dengan ["https://yourdomain.com"] di production
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)


# --- Endpoint Utama: Analisis Foto + Kuesioner ---
@app.post(
    "/api/analyze",
    response_model=AnalysisResponse,
    summary="Analisis kondisi kulit dan hasilkan rekomendasi skincare",
    tags=["Analysis"],
)
async def analyze_skin(
    photo: UploadFile = File(..., description="Foto wajah pengguna (JPEG/PNG)."),
    questionnaire_str: str = Form(..., alias="questionnaire", description="JSON string dari UserQuestionnaire."),
    db: Session = Depends(get_db),
):
    """
    Endpoint utama yang menerima foto wajah dan data kuesioner,
    lalu mengembalikan diagnosis visual, rekomendasi kandungan,
    peringatan medis, dan rekomendasi produk.

    - **photo**: File gambar wajah (multipart/form-data)
    - **questionnaire**: JSON string dari skema `UserQuestionnaire`
    """
    # --- 1. Validasi tipe file ---
    ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
    if photo.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Tipe file tidak didukung: '{photo.content_type}'. Gunakan JPEG, PNG, atau WebP."
        )

    # --- 2. Parse dan validasi JSON kuesioner ---
    # Menggunakan Pydantic v2 `model_validate_json` untuk parsing yang lebih aman dan efisien.
    try:
        questionnaire_data = UserQuestionnaire.model_validate_json(questionnaire_str)
    except Exception as e:
        logger.error(f"Gagal validasi kuesioner: {e}", exc_info=True)
        raise HTTPException(status_code=422, detail=f"Data kuesioner tidak valid. Pastikan format JSON benar. Error: {e}")

    # --- 3. Baca byte gambar untuk inferensi YOLO ---
    try:
        image_bytes = await photo.read()
        if len(image_bytes) == 0:
            raise HTTPException(status_code=400, detail="File gambar kosong.")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Gagal membaca file gambar: {str(e)}")

    # --- 4. Jalankan inferensi YOLOv8 (atau mock) ---
    logger.info(f"Menjalankan inferensi YOLO untuk file: {photo.filename}")
    detected_conditions = run_yolo_inference(image_bytes)
    logger.info(f"Kondisi terdeteksi: {detected_conditions}")

    # --- 5. Generate rekomendasi berdasarkan kondisi + kuesioner ---
    try:
        result = generate_recommendation(
            detected_conditions=detected_conditions,
            user_data=questionnaire_data,
            db=db,
        )
    except Exception as e:
        logger.error(f"Error saat generate rekomendasi: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Gagal memproses rekomendasi. Coba lagi.")

    return result


# --- Health Check ---
@app.get("/health", tags=["System"])
def health_check():
    """Endpoint untuk memverifikasi bahwa server berjalan."""
    return {"status": "ok", "service": "SkinSight AI API"}
