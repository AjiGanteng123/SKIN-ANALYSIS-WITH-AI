"""
seed.py - Script untuk mengisi database SQLite dengan data awal dari file CSV.
Jalankan sekali sebelum menjalankan server: python seed.py

Usage:
    python seed.py                    # Gunakan CSV default di folder /data
    python seed.py --reset            # Hapus semua data dan seed ulang
    python seed.py --ingredients path/to/ingredients.csv --products path/to/products.csv
"""

import argparse
import csv
import logging
import sys
from pathlib import Path

from sqlalchemy.exc import IntegrityError

from database import SessionLocal, engine
from models import Base, Ingredient, Product

# --- Konfigurasi Logger ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

# Path default file CSV
DEFAULT_INGREDIENTS_CSV = Path("data/ingredients.csv")
DEFAULT_PRODUCTS_CSV = Path("data/products.csv")


def create_tables():
    """Membuat semua tabel database jika belum ada."""
    logger.info("Membuat tabel database...")
    Base.metadata.create_all(bind=engine)
    logger.info("Tabel berhasil dibuat.")


def reset_tables():
    """Menghapus dan membuat ulang semua tabel (HATI-HATI: menghapus semua data!)."""
    logger.warning("RESET MODE: Menghapus semua tabel...")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    logger.info("Tabel berhasil di-reset.")


def seed_ingredients(csv_path: Path, db) -> int:
    """
    Membaca file ingredients.csv dan memasukkan data ke tabel 'ingredients'.

    Format CSV yang diharapkan (header row wajib ada):
    name,category,target_condition,is_safe_for_pregnancy,clash_with

    Returns:
        int: Jumlah record yang berhasil diinsert.
    """
    if not csv_path.exists():
        logger.error(f"File tidak ditemukan: {csv_path}")
        logger.info("Membuat data sample ingredients...")
        return _seed_ingredients_default(db)

    inserted = 0
    skipped = 0

    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        # Validasi header CSV
        required_headers = {"name", "category", "target_condition", "is_safe_for_pregnancy", "clash_with"}
        if not required_headers.issubset(set(reader.fieldnames or [])):
            logger.error(f"Header CSV tidak lengkap. Diperlukan: {required_headers}")
            logger.error(f"Header ditemukan: {reader.fieldnames}")
            sys.exit(1)

        for row_num, row in enumerate(reader, start=2):
            try:
                # Parse boolean dari string CSV
                is_safe = row["is_safe_for_pregnancy"].strip().lower() in ("true", "1", "yes", "ya")

                ingredient = Ingredient(
                    name=row["name"].strip(),
                    category=row["category"].strip(),
                    target_condition=row["target_condition"].strip(),
                    is_safe_for_pregnancy=is_safe,
                    clash_with=row["clash_with"].strip(),
                )
                db.add(ingredient)
                db.flush()  # Flush per-row untuk deteksi duplikat lebih awal
                inserted += 1

            except IntegrityError:
                db.rollback()
                logger.warning(f"Baris {row_num}: Ingredient '{row.get('name')}' sudah ada. Dilewati.")
                skipped += 1
            except KeyError as e:
                logger.error(f"Baris {row_num}: Kolom tidak ditemukan: {e}")
                skipped += 1

    db.commit()
    logger.info(f"Ingredients: {inserted} diinsert, {skipped} dilewati.")
    return inserted


def seed_products(csv_path: Path, db) -> int:
    """
    Membaca file products.csv dan memasukkan data ke tabel 'products'.

    Format CSV yang diharapkan (header row wajib ada):
    brand,product_name,product_type,core_ingredients

    Returns:
        int: Jumlah record yang berhasil diinsert.
    """
    if not csv_path.exists():
        logger.error(f"File tidak ditemukan: {csv_path}")
        logger.info("Membuat data sample products...")
        return _seed_products_default(db)

    inserted = 0
    skipped = 0

    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        required_headers = {"brand", "product_name", "product_type", "core_ingredients"}
        if not required_headers.issubset(set(reader.fieldnames or [])):
            logger.error(f"Header CSV tidak lengkap. Diperlukan: {required_headers}")
            sys.exit(1)

        for row_num, row in enumerate(reader, start=2):
            try:
                product = Product(
                    brand=row["brand"].strip(),
                    product_name=row["product_name"].strip(),
                    product_type=row["product_type"].strip(),
                    core_ingredients=row["core_ingredients"].strip(),
                )
                db.add(product)
                db.flush()
                inserted += 1

            except IntegrityError:
                db.rollback()
                logger.warning(f"Baris {row_num}: Produk '{row.get('product_name')}' sudah ada. Dilewati.")
                skipped += 1
            except KeyError as e:
                logger.error(f"Baris {row_num}: Kolom tidak ditemukan: {e}")
                skipped += 1

    db.commit()
    logger.info(f"Products: {inserted} diinsert, {skipped} dilewati.")
    return inserted


def _seed_ingredients_default(db) -> int:
    """Data sample ingredients jika CSV tidak tersedia (untuk demo/development)."""
    sample_ingredients = [
        Ingredient(name="Niacinamide", category="active", target_condition="Acne,Hyperpigmentation,Enlarged_Pores,Oily_Skin", is_safe_for_pregnancy=True, clash_with="Vitamin C"),
        Ingredient(name="Salicylic Acid", category="exfoliant", target_condition="Acne,Comedonal_Acne,Enlarged_Pores", is_safe_for_pregnancy=False, clash_with="Retinol,Vitamin C"),
        Ingredient(name="Retinol", category="active", target_condition="Fine_Lines,Hyperpigmentation,Acne,Enlarged_Pores", is_safe_for_pregnancy=False, clash_with="Vitamin C,AHA,BHA,Benzoyl Peroxide"),
        Ingredient(name="Vitamin C", category="active", target_condition="Hyperpigmentation,Fine_Lines,Dull_Skin", is_safe_for_pregnancy=True, clash_with="Niacinamide,Retinol,AHA,BHA"),
        Ingredient(name="Hyaluronic Acid", category="humectant", target_condition="Dry_Skin,Fine_Lines,Sensitive_Skin", is_safe_for_pregnancy=True, clash_with=""),
        Ingredient(name="Azelaic Acid", category="active", target_condition="Acne,Rosacea,Hyperpigmentation,Melasma", is_safe_for_pregnancy=True, clash_with=""),
        Ingredient(name="Centella Asiatica", category="active", target_condition="Sensitive_Skin,Rosacea,Acne,Wound_Healing", is_safe_for_pregnancy=True, clash_with=""),
        Ingredient(name="Ceramide", category="emollient", target_condition="Dry_Skin,Sensitive_Skin,Eczema", is_safe_for_pregnancy=True, clash_with=""),
        Ingredient(name="Alpha Arbutin", category="active", target_condition="Hyperpigmentation,Melasma", is_safe_for_pregnancy=True, clash_with=""),
        Ingredient(name="Tranexamic Acid", category="active", target_condition="Melasma,Hyperpigmentation", is_safe_for_pregnancy=False, clash_with=""),
        Ingredient(name="Glycerin", category="humectant", target_condition="Dry_Skin,Sensitive_Skin", is_safe_for_pregnancy=True, clash_with=""),
        Ingredient(name="Zinc", category="active", target_condition="Acne,Oily_Skin", is_safe_for_pregnancy=True, clash_with=""),
        Ingredient(name="Benzoyl Peroxide", category="active", target_condition="Cystic_Acne,Comedonal_Acne", is_safe_for_pregnancy=False, clash_with="Retinol,Vitamin C"),
        Ingredient(name="Peptide", category="active", target_condition="Fine_Lines,Skin_Barrier", is_safe_for_pregnancy=True, clash_with=""),
        Ingredient(name="Squalane", category="emollient", target_condition="Dry_Skin,Sensitive_Skin,Oily_Skin", is_safe_for_pregnancy=True, clash_with=""),
    ]

    inserted = 0
    for ing in sample_ingredients:
        try:
            db.add(ing)
            db.flush()
            inserted += 1
        except IntegrityError:
            db.rollback()
            logger.warning(f"Sample ingredient '{ing.name}' sudah ada. Dilewati.")

    db.commit()
    return inserted


def _seed_products_default(db) -> int:
    """Data sample products jika CSV tidak tersedia."""
    sample_products = [
        Product(brand="The Ordinary", product_name="Niacinamide 10% + Zinc 1%", product_type="serum", core_ingredients="Niacinamide,Zinc"),
        Product(brand="The Ordinary", product_name="Hyaluronic Acid 2% + B5", product_type="serum", core_ingredients="Hyaluronic Acid,Vitamin B5"),
        Product(brand="The Ordinary", product_name="Salicylic Acid 2% Solution", product_type="toner", core_ingredients="Salicylic Acid"),
        Product(brand="The Ordinary", product_name="Retinol 0.5% in Squalane", product_type="serum", core_ingredients="Retinol,Squalane"),
        Product(brand="Paula's Choice", product_name="BHA Liquid Exfoliant 2%", product_type="toner", core_ingredients="Salicylic Acid,Green Tea Extract"),
        Product(brand="Cosrx", product_name="Advanced Snail 96 Mucin Power Essence", product_type="serum", core_ingredients="Snail Secretion Filtrate,Hyaluronic Acid"),
        Product(brand="Wardah", product_name="White Secret Perfect Bright Serum", product_type="serum", core_ingredients="Niacinamide,Vitamin C,Alpha Arbutin"),
        Product(brand="Somethinc", product_name="Niacinamide + Moisture Beet Serum", product_type="serum", core_ingredients="Niacinamide,Hyaluronic Acid,Glycerin"),
        Product(brand="Azarine", product_name="Hydrasoothe Gel Moisturizer", product_type="moisturizer", core_ingredients="Centella Asiatica,Ceramide,Glycerin"),
        Product(brand="Emina", product_name="Acne Solution Serum", product_type="spot_treatment", core_ingredients="Salicylic Acid,Niacinamide,Zinc"),
    ]

    inserted = 0
    for prod in sample_products:
        try:
            db.add(prod)
            db.flush()
            inserted += 1
        except IntegrityError:
            db.rollback()
            logger.warning(f"Sample product '{prod.product_name}' sudah ada. Dilewati.")

    db.commit()
    return inserted


def main():
    """Entry point utama script seeder."""
    parser = argparse.ArgumentParser(description="Seed database skincare AI dari file CSV.")
    parser.add_argument("--reset", action="store_true", help="Reset database sebelum seeding.")
    parser.add_argument("--ingredients", type=Path, default=DEFAULT_INGREDIENTS_CSV, help="Path ke file ingredients.csv")
    parser.add_argument("--products", type=Path, default=DEFAULT_PRODUCTS_CSV, help="Path ke file products.csv")
    args = parser.parse_args()

    logger.info("=" * 50)
    logger.info("SkinSight AI - Database Seeder")
    logger.info("=" * 50)

    # Inisialisasi atau reset tabel
    if args.reset:
        reset_tables()
    else:
        create_tables()

    db = SessionLocal()
    try:
        # Seed ingredients
        logger.info(f"Seeding ingredients dari: {args.ingredients}")
        total_ing = seed_ingredients(args.ingredients, db)

        # Seed products
        logger.info(f"Seeding products dari: {args.products}")
        total_prod = seed_products(args.products, db)

        logger.info("=" * 50)
        logger.info(f"✅ Seeding selesai: {total_ing} ingredients, {total_prod} products.")
        logger.info("=" * 50)

    except Exception as e:
        logger.error(f"Error fatal saat seeding: {e}", exc_info=True)
        db.rollback()
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
