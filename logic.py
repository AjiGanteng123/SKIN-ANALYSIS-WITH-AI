"""
logic.py - Mesin logika rekomendasi skincare berbasis rule-based system.
Mengombinasikan hasil deteksi visual (YOLO) dengan data kuesioner pengguna
untuk menghasilkan rekomendasi yang aman, personal, dan bebas konflik bahan.
"""

import logging
from sqlalchemy.orm import Session
from sqlalchemy import or_

from models import Ingredient, Product
from schemas import UserQuestionnaire, ProductRecommendation

logger = logging.getLogger(__name__)


# --- Mapping kondisi kulit ke bahan aktif yang relevan ---
# Digunakan sebagai baseline sebelum query database.
CONDITION_TO_INGREDIENT_MAP: dict[str, list[str]] = {
    "cystic acne": ["niacinamide", "salicylic acid", "benzoyl peroxide", "azelaic acid", "zinc"],
    "comedonal acne": ["salicylic acid", "niacinamide", "retinol", "glycolic acid"],
    "hyperpigmentation": ["vitamin c", "niacinamide", "kojic acid", "alpha arbutin", "tranexamic acid"],
    "melasma": ["tranexamic acid", "kojic acid", "alpha arbutin", "azelaic acid"],
    "dry skin": ["hyaluronic acid", "ceramide", "glycerin", "squalane", "shea butter"],
    "oily skin": ["niacinamide", "salicylic acid", "zinc", "clay"],
    "sensitive skin": ["centella asiatica", "ceramide", "aloe vera", "panthenol"],
    "rosacea": ["azelaic acid", "centella asiatica", "green tea extract", "niacinamide"],
    "fine lines": ["retinol", "peptide", "hyaluronic acid", "vitamin c"],
    "enlarged pores": ["niacinamide", "salicylic acid", "retinol", "aha"],
}

# Bahan yang TIDAK AMAN untuk ibu hamil/menyusui (referensi: AAD & dermatologi klinis)
UNSAFE_FOR_PREGNANCY = {
    "retinol", "tretinoin", "retinoid", "retinaldehyde",
    "salicylic acid",  # Dosis tinggi topikal
    "benzoyl peroxide",
    "hydroquinone",
    "chemical sunscreen",  # Oxybenzone, avobenzone
    "essential oils",
}

# Pasangan bahan yang saling bertabrakan (konflik kimia/pH)
KNOWN_CLASHES: dict[str, set[str]] = {
    "vitamin c": {"niacinamide", "aha", "bha", "retinol"},
    "retinol": {"vitamin c", "aha", "bha", "benzoyl peroxide"},
    "aha": {"vitamin c", "retinol", "bha"},  # Bisa digabung dengan hati-hati, tapi defaultnya clash
    "bha": {"vitamin c", "retinol"},
    "benzoyl peroxide": {"retinol", "vitamin c"},
    "niacinamide": {"vitamin c"},  # Mitos umum, tapi tetap dimasukkan sebagai cautious flag
}


def _get_targeted_ingredients(
    detected_conditions: list[str],
    skin_type: str,
) -> list[str]:
    """
    Mengumpulkan semua kandidat bahan berdasarkan kondisi yang terdeteksi YOLO
    dan tipe kulit dari kuesioner.

    Returns:
        list[str]: Daftar nama bahan (lowercase, unik) yang relevan.
    """
    candidates: set[str] = set()

    for condition in detected_conditions:
        key = condition.lower()
        if key in CONDITION_TO_INGREDIENT_MAP:
            candidates.update(CONDITION_TO_INGREDIENT_MAP[key])

    # Tambahkan rekomendasi berdasarkan tipe kulit dari kuesioner
    skin_key = skin_type.lower() + " skin"
    if skin_key in CONDITION_TO_INGREDIENT_MAP:
        candidates.update(CONDITION_TO_INGREDIENT_MAP[skin_key])

    logger.debug(f"Kandidat bahan awal: {candidates}")
    return list(candidates)


def _filter_by_pregnancy_safety(
    candidates: list[str],
    is_pregnant: bool,
    db: Session,
) -> tuple[list[str], list[str]]:
    """
    Memfilter bahan yang tidak aman untuk ibu hamil/menyusui.

    Args:
        candidates: Daftar bahan kandidat.
        is_pregnant: Flag dari kuesioner.
        db: Sesi database.

    Returns:
        tuple: (bahan_aman, peringatan_list)
    """
    warnings: list[str] = []

    if not is_pregnant:
        return candidates, warnings

    # Query database: ambil ingredients yang is_safe_for_pregnancy == True
    safe_from_db = db.query(Ingredient.name).filter(
        Ingredient.is_safe_for_pregnancy == True,
        Ingredient.name.in_([c.title() for c in candidates])  # Case-insensitive match
    ).all()

    safe_names_db = {row.name.lower() for row in safe_from_db}

    # Fallback: gunakan daftar hardcoded jika bahan tidak ada di database
    safe_candidates = []
    for ingredient in candidates:
        if ingredient.lower() in UNSAFE_FOR_PREGNANCY:
            warnings.append(
                f"⚠️ {ingredient.title()} DIHAPUS dari rekomendasi: tidak aman untuk kehamilan/menyusui."
            )
        else:
            safe_candidates.append(ingredient)

    if warnings:
        warnings.insert(0, "🤰 Mode Kehamilan Aktif: Beberapa bahan aktif telah difilter untuk keselamatan Anda.")

    logger.info(f"Filter kehamilan: {len(candidates)} → {len(safe_candidates)} bahan")
    return safe_candidates, warnings


def _filter_by_clashes(
    candidates: list[str],
    current_actives: list[str],
    db: Session,
) -> tuple[list[str], list[str]]:
    """
    Memfilter bahan yang bertabrakan (clash) dengan bahan aktif yang sedang dipakai pengguna.
    Pengecekan dilakukan dua arah: database clash_with DAN hardcoded KNOWN_CLASHES.

    Args:
        candidates: Daftar bahan kandidat setelah filter kehamilan.
        current_actives: Bahan aktif yang sedang dipakai pengguna (dari kuesioner).
        db: Sesi database.

    Returns:
        tuple: (bahan_aman, peringatan_list)
    """
    if not current_actives:
        return candidates, []

    warnings: list[str] = []
    clashing_ingredients: set[str] = set()
    current_lower = {a.lower() for a in current_actives}

    # --- Metode 1: Cek database (kolom clash_with di tabel ingredients) ---
    db_ingredients = db.query(Ingredient).filter(
        Ingredient.name.in_([c.title() for c in candidates])
    ).all()

    for ing in db_ingredients:
        clash_list = ing.get_clash_list()
        for clash_item in clash_list:
            if clash_item in current_lower:
                clashing_ingredients.add(ing.name.lower())
                warnings.append(
                    f"⚡ Konflik Bahan: {ing.name} bertabrakan dengan {clash_item.title()} "
                    f"yang sedang Anda gunakan."
                )

    # --- Metode 2: Cek hardcoded KNOWN_CLASHES sebagai fallback/validasi tambahan ---
    for candidate in candidates:
        cand_lower = candidate.lower()
        if cand_lower in KNOWN_CLASHES:
            for clash_target in KNOWN_CLASHES[cand_lower]:
                if clash_target in current_lower and cand_lower not in clashing_ingredients:
                    clashing_ingredients.add(cand_lower)
                    warnings.append(
                        f"⚡ Konflik Bahan: {candidate.title()} tidak disarankan bersamaan "
                        f"dengan {clash_target.title()} yang sedang Anda gunakan."
                    )

    # Filter: buang bahan yang clash
    safe_candidates = [c for c in candidates if c.lower() not in clashing_ingredients]

    logger.info(
        f"Filter clash: {len(candidates)} → {len(safe_candidates)} bahan "
        f"(dihapus: {clashing_ingredients})"
    )
    return safe_candidates, warnings


def _query_matching_products(
    safe_ingredients: list[str],
    db: Session,
    limit: int = 5,
) -> list[ProductRecommendation]:
    """
    Query database untuk produk yang core_ingredients-nya mengandung
    minimal satu dari bahan yang sudah lolos filter.

    SQLAlchemy menggunakan OR filter karena SQLite tidak support native array.
    Matching dilakukan dengan LIKE untuk substring match di kolom CSV.

    Args:
        safe_ingredients: Daftar bahan yang aman untuk direkomendasikan.
        db: Sesi database.
        limit: Maksimum jumlah produk yang dikembalikan.

    Returns:
        list[ProductRecommendation]: Daftar produk dengan alasan rekomendasi.
    """
    if not safe_ingredients:
        return []

    # Bangun filter OR: produk yang mengandung minimal satu bahan dari safe_ingredients
    like_filters = [
        Product.core_ingredients.ilike(f"%{ingredient}%")
        for ingredient in safe_ingredients
    ]

    matched_products = db.query(Product).filter(
        or_(*like_filters)
    ).limit(limit).all()

    result: list[ProductRecommendation] = []
    for product in matched_products:
        product_ings = product.get_core_ingredients_list()

        # Temukan bahan mana yang menjadi alasan rekomendasi (intersection)
        matching_ings = [
            ing for ing in safe_ingredients
            if any(ing.lower() in p_ing for p_ing in product_ings)
        ]
        match_reason = f"Mengandung: {', '.join([m.title() for m in matching_ings[:3]])}"

        result.append(ProductRecommendation(
            brand=product.brand,
            product_name=product.product_name,
            product_type=product.product_type,
            core_ingredients=product.get_core_ingredients_list(),
            match_reason=match_reason,
        ))

    return result


def _build_medical_warnings(
    is_pregnant: bool,
    sensitive_skin: bool,
    safe_ingredients: list[str],
    detected_conditions: list[str],
) -> list[str]:
    """
    Menghasilkan peringatan medis umum berdasarkan profil pengguna.
    Bukan untuk menggantikan konsultasi dokter.
    """
    warnings: list[str] = []

    if sensitive_skin:
        warnings.append(
            "🔴 Kulit Sensitif Terdeteksi: Lakukan patch test 24-48 jam sebelum menggunakan "
            "produk baru. Mulai dengan konsentrasi rendah."
        )

    cystic_conditions = {"cystic acne", "nodular acne"}
    if any(c.lower() in cystic_conditions for c in detected_conditions):
        warnings.append(
            "🏥 Acne Cystic/Nodular memerlukan penanganan dokter spesialis kulit (SpKK). "
            "Rekomendasi ini bersifat supportif, bukan pengganti resep medis."
        )

    if "retinol" in safe_ingredients:
        warnings.append(
            "🌙 Retinol: Gunakan hanya di malam hari. Selalu gunakan SPF di siang hari. "
            "Mulai dengan frekuensi 2x seminggu untuk menghindari purging berlebihan."
        )

    if "vitamin c" in safe_ingredients:
        warnings.append(
            "☀️ Vitamin C: Optimal digunakan di pagi hari sebelum sunscreen untuk efek antioksidan maksimal."
        )

    warnings.append(
        "ℹ️ Disclaimer: Sistem AI ini bukan pengganti diagnosis medis. "
        "Konsultasikan dengan dokter kulit untuk kondisi yang persisten."
    )

    return warnings


# --- Fungsi Utama: Generate Recommendation ---
def generate_recommendation(
    detected_conditions: list[str],
    user_data: UserQuestionnaire,
    db: Session,
) -> dict:
    """
    Fungsi inti yang mengombinasikan semua komponen rekomendasi:
    1. Mapping kondisi → kandidat bahan
    2. Filter kehamilan
    3. Filter konflik bahan (clash)
    4. Query produk dari database
    5. Susun peringatan medis

    Args:
        detected_conditions: List kondisi kulit dari inferensi YOLOv8.
        user_data: Data kuesioner yang sudah divalidasi Pydantic.
        db: Sesi database SQLAlchemy.

    Returns:
        dict: Response JSON yang siap dikembalikan ke client.
    """
    all_warnings: list[str] = []

    # Step 1: Kumpulkan kandidat bahan berdasarkan kondisi + tipe kulit
    candidates = _get_targeted_ingredients(
        detected_conditions=detected_conditions,
        skin_type=user_data.skin_type.value,
    )

    if not candidates:
        logger.warning("Tidak ada kandidat bahan ditemukan untuk kondisi yang terdeteksi.")
        return {
            "diagnosis_visual": detected_conditions,
            "rekomendasi_kandungan": [],
            "peringatan_medis": ["Tidak ada rekomendasi yang dapat dibuat untuk kondisi ini. Konsultasikan ke dokter."],
            "rekomendasi_produk": [],
        }

    # Step 2: Filter kehamilan
    safe_candidates, pregnancy_warnings = _filter_by_pregnancy_safety(
        candidates=candidates,
        is_pregnant=user_data.is_pregnant_or_nursing,
        db=db,
    )
    all_warnings.extend(pregnancy_warnings)

    # Step 3: Filter konflik bahan dengan current_actives pengguna
    final_candidates, clash_warnings = _filter_by_clashes(
        candidates=safe_candidates,
        current_actives=user_data.current_actives,
        db=db,
    )
    all_warnings.extend(clash_warnings)

    # Step 4: Query produk dari database yang cocok
    recommended_products = _query_matching_products(
        safe_ingredients=final_candidates,
        db=db,
    )

    # Step 5: Tambahkan peringatan medis umum
    medical_warnings = _build_medical_warnings(
        is_pregnant=user_data.is_pregnant_or_nursing,
        sensitive_skin=user_data.sensitive_skin,
        safe_ingredients=final_candidates,
        detected_conditions=detected_conditions,
    )
    all_warnings.extend(medical_warnings)

    logger.info(
        f"Rekomendasi selesai: {len(final_candidates)} bahan, "
        f"{len(recommended_products)} produk, {len(all_warnings)} peringatan."
    )

    return {
        "diagnosis_visual": detected_conditions,
        "rekomendasi_kandungan": [c.title() for c in final_candidates],
        "peringatan_medis": all_warnings,
        "rekomendasi_produk": recommended_products,
    }
