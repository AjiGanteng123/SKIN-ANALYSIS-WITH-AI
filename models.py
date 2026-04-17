"""
models.py - Definisi skema tabel database menggunakan SQLAlchemy ORM.
Setiap class merepresentasikan satu tabel di database SQLite.
"""

from sqlalchemy import Boolean, Column, Integer, String, Text
from database import Base


class Ingredient(Base):
    """
    Tabel 'ingredients': Menyimpan data bahan aktif skincare beserta metadata keamanannya.

    Kolom:
    - id             : Primary key (auto-increment)
    - name           : Nama bahan (unik), misal: "Niacinamide", "Retinol"
    - category       : Klasifikasi fungsi bahan (active | humectant | emollient | occlusive | exfoliant | sunscreen)
    - target_condition: Kondisi kulit yang ditarget, disimpan sebagai string CSV
                        misal: "Acne,Hyperpigmentation,Enlarged_Pores"
    - is_safe_for_pregnancy: Flag keamanan untuk ibu hamil/menyusui
    - clash_with     : Bahan-bahan yang tidak boleh dipakai bersamaan (string CSV)
                        misal: "Vitamin C,AHA,BHA"
    """

    __tablename__ = "ingredients"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    category = Column(String(50), nullable=False)
    target_condition = Column(Text, nullable=False, default="")
    is_safe_for_pregnancy = Column(Boolean, nullable=False, default=True)
    clash_with = Column(Text, nullable=False, default="")  # CSV string, misal: "Retinol,BHA"

    def __repr__(self) -> str:
        return f"<Ingredient(name='{self.name}', category='{self.category}')>"

    def get_clash_list(self) -> list[str]:
        """Parse kolom clash_with dari CSV string menjadi list Python."""
        if not self.clash_with:
            return []
        return [item.strip().lower() for item in self.clash_with.split(",") if item.strip()]

    def get_target_conditions(self) -> list[str]:
        """Parse kolom target_condition dari CSV string menjadi list Python."""
        if not self.target_condition:
            return []
        return [item.strip().lower() for item in self.target_condition.split(",") if item.strip()]


class Product(Base):
    """
    Tabel 'products': Menyimpan data produk skincare yang tersedia untuk direkomendasikan.

    Kolom:
    - id              : Primary key (auto-increment)
    - brand           : Nama merek produk, misal: "The Ordinary", "Wardah"
    - product_name    : Nama lengkap produk
    - product_type    : Jenis produk (serum | moisturizer | toner | cleanser | sunscreen | spot_treatment)
    - core_ingredients: Bahan-bahan utama produk (string CSV), misal: "Niacinamide,Zinc,Hyaluronic Acid"
    """

    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    brand = Column(String(100), nullable=False)
    product_name = Column(String(200), nullable=False)
    product_type = Column(String(50), nullable=False)
    core_ingredients = Column(Text, nullable=False, default="")

    def __repr__(self) -> str:
        return f"<Product(brand='{self.brand}', name='{self.product_name}')>"

    def get_core_ingredients_list(self) -> list[str]:
        """Parse kolom core_ingredients dari CSV string menjadi list Python (lowercase)."""
        if not self.core_ingredients:
            return []
        return [item.strip().lower() for item in self.core_ingredients.split(",") if item.strip()]
