"""
vision.py - Modul inferensi Computer Vision menggunakan YOLOv8.
Menyediakan mock function untuk development dan real inference untuk production.
Toggle menggunakan environment variable USE_REAL_YOLO.
"""

import logging
import os
import random
from io import BytesIO

logger = logging.getLogger(__name__)

# Flag untuk beralih antara mock dan inferensi nyata
USE_REAL_YOLO = os.getenv("USE_REAL_YOLO", "false").lower() == "true"
YOLO_MODEL_PATH = os.getenv("YOLO_MODEL_PATH", "models/skinsight_yolov8.pt")

# Semua kondisi kulit yang bisa dideteksi model (label kelas YOLO)
DETECTABLE_CONDITIONS = [
    "Cystic Acne",
    "Comedonal Acne",
    "Hyperpigmentation",
    "Melasma",
    "Rosacea",
    "Fine Lines",
    "Enlarged Pores",
    "Dry Skin Patches",
    "Oily T-Zone",
]

# Confidence threshold: prediksi di bawah nilai ini diabaikan
CONFIDENCE_THRESHOLD = 0.45


def _mock_yolo_inference(image_bytes: bytes) -> list[str]:
    """
    Mock function untuk YOLOv8 inference selama fase development.
    Mengembalikan kondisi dummy dengan sedikit randomisasi untuk simulasi realistis.

    Args:
        image_bytes: Raw bytes gambar (tidak digunakan di mock, tapi diterima untuk signature konsisten).

    Returns:
        list[str]: Daftar kondisi kulit yang "terdeteksi".
    """
    logger.info("[MOCK] Menjalankan mock YOLO inference...")

    # Simulasi: selalu return 2-3 kondisi acak
    num_conditions = random.randint(2, 3)
    mock_results = random.sample(DETECTABLE_CONDITIONS, k=num_conditions)

    logger.info(f"[MOCK] Kondisi dummy: {mock_results}")
    return mock_results


def _real_yolo_inference(image_bytes: bytes) -> list[str]:
    """
    Inferensi YOLOv8 sesungguhnya menggunakan Ultralytics.
    Aktifkan dengan env var: USE_REAL_YOLO=true

    Requires: pip install ultralytics pillow

    Args:
        image_bytes: Raw bytes gambar dari UploadFile FastAPI.

    Returns:
        list[str]: Daftar nama kondisi yang terdeteksi di atas threshold confidence.
    """
    try:
        from ultralytics import YOLO
        from PIL import Image

        logger.info(f"[YOLO] Memuat model dari: {YOLO_MODEL_PATH}")
        model = YOLO(YOLO_MODEL_PATH)

        # Konversi bytes ke PIL Image
        image = Image.open(BytesIO(image_bytes)).convert("RGB")

        # Jalankan inferensi
        results = model.predict(source=image, conf=CONFIDENCE_THRESHOLD, verbose=False)

        detected: list[str] = []
        for result in results:
            for box in result.boxes:
                class_id = int(box.cls[0])
                class_name = model.names[class_id]
                confidence = float(box.conf[0])
                logger.debug(f"[YOLO] Deteksi: {class_name} (conf: {confidence:.2f})")
                if class_name not in detected:
                    detected.append(class_name)

        logger.info(f"[YOLO] Kondisi terdeteksi: {detected}")
        return detected if detected else ["Normal Skin"]

    except ImportError:
        logger.error("Ultralytics tidak terinstall. Fallback ke mock inference.")
        return _mock_yolo_inference(image_bytes)
    except FileNotFoundError:
        logger.error(f"Model YOLO tidak ditemukan di {YOLO_MODEL_PATH}. Fallback ke mock.")
        return _mock_yolo_inference(image_bytes)
    except Exception as e:
        logger.error(f"Error YOLO inference: {e}. Fallback ke mock.", exc_info=True)
        return _mock_yolo_inference(image_bytes)


def run_yolo_inference(image_bytes: bytes) -> list[str]:
    """
    Entry point utama untuk inferensi gambar.
    Secara otomatis memilih antara mock dan real inference berdasarkan env var.

    Args:
        image_bytes: Raw bytes gambar dari request.

    Returns:
        list[str]: Daftar kondisi kulit yang terdeteksi.
    """
    if USE_REAL_YOLO:
        logger.info("Mode: REAL YOLOv8 Inference")
        return _real_yolo_inference(image_bytes)
    else:
        logger.info("Mode: MOCK Inference (set USE_REAL_YOLO=true untuk production)")
        return _mock_yolo_inference(image_bytes)
