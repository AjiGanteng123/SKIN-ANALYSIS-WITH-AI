# SkinSight AI Backend

Sistem rekomendasi skincare berbasis Computer Vision (YOLOv8) dan Rule-Based Engine.

## Struktur Direktori

```
skincare-ai-backend/
├── main.py              # Entry point FastAPI + CORS + Endpoint /api/analyze
├── database.py          # Konfigurasi SQLAlchemy engine & session dependency
├── models.py            # ORM models: Ingredient, Product
├── schemas.py           # Pydantic schemas: UserQuestionnaire, AnalysisResponse
├── logic.py             # Mesin rekomendasi: filter kehamilan, clash detection, query produk
├── vision.py            # Modul YOLO inference (mock + real)
├── seed.py              # Database seeder dari CSV
├── requirements.txt
└── data/
    ├── ingredients.csv  # Dataset bahan skincare
    └── products.csv     # Dataset produk skincare
```

## Setup & Menjalankan

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Seed database (pertama kali saja)
python seed.py

# 3. Jalankan server development
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# 4. Akses dokumentasi API interaktif
# http://localhost:8000/docs
```

## Contoh Request ke /api/analyze

```bash
curl -X POST "http://localhost:8000/api/analyze" \
  -F "photo=@/path/to/face.jpg" \
  -F 'questionnaire={"is_pregnant_or_nursing":false,"skin_type":"Oily","sensitive_skin":false,"current_actives":["Vitamin C"]}'
```

## Contoh Response

```json
{
  "diagnosis_visual": ["Cystic Acne", "Hyperpigmentation"],
  "rekomendasi_kandungan": ["Niacinamide", "Azelaic Acid", "Alpha Arbutin"],
  "peringatan_medis": [
    "⚡ Konflik Bahan: Salicylic Acid bertabrakan dengan Vitamin C yang sedang Anda gunakan.",
    "🏥 Acne Cystic/Nodular memerlukan penanganan dokter spesialis kulit.",
    "ℹ️ Disclaimer: Sistem AI ini bukan pengganti diagnosis medis."
  ],
  "rekomendasi_produk": [
    {
      "brand": "The Ordinary",
      "product_name": "Niacinamide 10% + Zinc 1%",
      "product_type": "serum",
      "core_ingredients": ["niacinamide", "zinc"],
      "match_reason": "Mengandung: Niacinamide, Zinc"
    }
  ]
}
```

## Environment Variables

| Variable         | Default  | Deskripsi                                   |
|-----------------|----------|---------------------------------------------|
| USE_REAL_YOLO   | false    | Set `true` untuk aktifkan inferensi YOLOv8  |
| YOLO_MODEL_PATH | models/skinsight_yolov8.pt | Path ke model YOLO |

## Format CSV

### ingredients.csv
```
name,category,target_condition,is_safe_for_pregnancy,clash_with
Niacinamide,active,"Acne,Hyperpigmentation",true,Vitamin C
```

### products.csv
```
brand,product_name,product_type,core_ingredients
The Ordinary,Niacinamide 10% + Zinc 1%,serum,"Niacinamide,Zinc"
```
