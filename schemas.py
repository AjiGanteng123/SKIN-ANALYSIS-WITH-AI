"""
schemas.py - Skema validasi data menggunakan Pydantic v2.
Digunakan untuk validasi input request dan serialisasi output response.
"""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, field_validator


# --- Enum untuk nilai terbatas ---
class SkinType(str, Enum):
    """Tipe kulit yang valid berdasarkan klasifikasi dermatologi standar."""
    OILY = "Oily"
    DRY = "Dry"
    NORMAL = "Normal"
    COMBINATION = "Combination"


# --- Skema Input: Kuesioner Pengguna (Anamnesis) ---
class UserQuestionnaire(BaseModel):
    """
    Data kuesioner anamnesis pengguna.
    Dikirim sebagai JSON string dalam Form Data bersama file foto.
    """

    is_pregnant_or_nursing: bool = Field(
        default=False,
        description="True jika pengguna sedang hamil atau menyusui."
    )
    skin_type: SkinType = Field(
        ...,
        description="Tipe kulit dominan pengguna."
    )
    sensitive_skin: bool = Field(
        default=False,
        description="True jika pengguna memiliki kulit sensitif/reaktif."
    )
    current_actives: list[str] = Field(
        default_factory=list,
        description="Daftar bahan aktif yang sedang digunakan pengguna, misal: ['Retinol', 'Vitamin C']."
    )
    known_allergies: Optional[list[str]] = Field(
        default=None,
        description="Daftar bahan yang diketahui menyebabkan alergi pada pengguna."
    )

    @field_validator("current_actives", mode="before")
    @classmethod
    def normalize_actives(cls, v):
        """Normalisasi semua nama bahan aktif ke lowercase dan hilangkan spasi berlebih."""
        if isinstance(v, list):
            return [item.strip().lower() for item in v if isinstance(item, str)]
        return v

    model_config = {
        "json_schema_extra": {
            "example": {
                "is_pregnant_or_nursing": False,
                "skin_type": "Oily",
                "sensitive_skin": False,
                "current_actives": ["Vitamin C", "Niacinamide"],
                "known_allergies": []
            }
        }
    }


# --- Skema Output: Detail Produk ---
class ProductRecommendation(BaseModel):
    """Representasi satu produk dalam response rekomendasi."""
    brand: str
    product_name: str
    product_type: str
    core_ingredients: list[str]
    match_reason: str = Field(description="Alasan produk ini direkomendasikan.")


# --- Skema Output: Response Analisis Lengkap ---
class AnalysisResponse(BaseModel):
    """
    Response lengkap dari endpoint POST /api/analyze.
    Berisi hasil diagnosis visual, rekomendasi kandungan, peringatan, dan produk.
    """

    diagnosis_visual: list[str] = Field(
        description="Kondisi kulit yang terdeteksi oleh model Computer Vision."
    )
    rekomendasi_kandungan: list[str] = Field(
        description="Daftar bahan aktif yang direkomendasikan berdasarkan kondisi dan profil pengguna."
    )
    peringatan_medis: list[str] = Field(
        description="Peringatan keamanan, konflik bahan, atau catatan medis penting."
    )
    rekomendasi_produk: list[ProductRecommendation] = Field(
        description="Daftar produk yang sesuai dengan rekomendasi kandungan."
    )

    model_config = {"from_attributes": True}
