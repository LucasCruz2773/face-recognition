"""
Serviço de reconhecimento facial: carrega banco de rostos e compara uma imagem.
"""

from dataclasses import dataclass
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from deepface import DeepFace

from app.config import (
    ALLOWED_EXTENSIONS,
    DEFAULT_IMAGES_DIR,
    DEFAULT_MODEL,
    DEFAULT_THRESHOLD,
)


@dataclass
class CompareResult:
    """Resultado da comparação de uma imagem com o banco de rostos."""

    match_name: str | None  # Nome do arquivo que mais se parece (sem extensão)
    similarity_pct: float  # 0–100, quanto maior mais parecido
    distance: float  # Distância cosseno (0 = idêntico)
    matched: bool  # True se similarity >= limiar
    total_in_bank: int  # Quantidade de rostos no banco


def _cosine_distance(a: np.ndarray, b: np.ndarray) -> float:
    """Distância de cosseno entre dois vetores (0 = idênticos)."""
    sim = np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-8)
    return float(1 - sim)


def load_face_bank(
    images_dir: Path | str,
    model: str = DEFAULT_MODEL,
) -> list[tuple[str, np.ndarray]]:
    """
    Carrega embeddings dos rostos na pasta de referência.

    Args:
        images_dir: Pasta contendo imagens (uma por pessoa; nome do arquivo = identidade).
        model: Nome do modelo DeepFace.

    Returns:
        Lista de (nome_sem_extensão, embedding).
    """
    bank: list[tuple[str, np.ndarray]] = []
    path = Path(images_dir)
    if not path.is_dir():
        return bank

    for file in sorted(path.iterdir()):
        if file.suffix.lower() not in ALLOWED_EXTENSIONS:
            continue
        try:
            reps = DeepFace.represent(
                img_path=str(file),
                model_name=model,
                enforce_detection=False,
            )
            if reps and len(reps) > 0 and "embedding" in reps[0]:
                name = file.stem
                bank.append((name, np.array(reps[0]["embedding"])))
        except Exception:
            continue
    return bank


def load_face_bank_from_bytes(
    items: list[tuple[str, bytes, str]],
    model: str = DEFAULT_MODEL,
) -> list[tuple[str, np.ndarray]]:
    """
    Carrega embeddings a partir de imagens em memória (ex.: vindas do GCS).

    Args:
        items: Lista de (nome_identidade, bytes_da_imagem, sufixo_com_ponto ex. ".jpg").
        model: Modelo DeepFace.

    Returns:
        Lista de (nome_sem_extensão, embedding).
    """
    bank: list[tuple[str, np.ndarray]] = []
    for name, raw, suffix in items:
        if not raw:
            continue
        ext = suffix if suffix.startswith(".") else f".{suffix}"
        if ext.lower() not in ALLOWED_EXTENSIONS:
            ext = ".jpg"
        try:
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                tmp.write(raw)
                tmp_path = tmp.name
            try:
                reps = DeepFace.represent(
                    img_path=tmp_path,
                    model_name=model,
                    enforce_detection=False,
                )
                if reps and len(reps) > 0 and "embedding" in reps[0]:
                    bank.append((name, np.array(reps[0]["embedding"])))
            finally:
                Path(tmp_path).unlink(missing_ok=True)
        except Exception:
            continue
    return bank


def compare_image(
    image_path: str | Path,
    images_dir: Path | str | None = None,
    bank: list[tuple[str, np.ndarray]] | None = None,
    model: str = DEFAULT_MODEL,
    threshold: float = DEFAULT_THRESHOLD,
) -> CompareResult:
    """
    Compara uma imagem com o banco de rostos e retorna o melhor match.

    Args:
        image_path: Caminho da imagem a comparar.
        images_dir: Pasta de referência (usado se bank não for passado).
        bank: Banco pré-carregado (evita recarregar a pasta).
        model: Modelo DeepFace.
        threshold: Limiar de distância; abaixo disso considera match.

    Returns:
        CompareResult com match_name, similarity_pct, distance, matched e total_in_bank.
    """
    image_path = Path(image_path)
    if not image_path.exists():
        raise FileNotFoundError(f"Imagem não encontrada: {image_path}")

    if bank is None:
        bank = load_face_bank(images_dir or DEFAULT_IMAGES_DIR, model)
    total = len(bank)

    if total == 0:
        return CompareResult(
            match_name=None,
            similarity_pct=0.0,
            distance=float("inf"),
            matched=False,
            total_in_bank=0,
        )

    try:
        reps = DeepFace.represent(
            img_path=str(image_path),
            model_name=model,
            enforce_detection=False,
        )
    except Exception as e:
        raise RuntimeError(f"Falha ao extrair rosto da imagem: {e}") from e

    if not reps or "embedding" not in reps[0]:
        return CompareResult(
            match_name=None,
            similarity_pct=0.0,
            distance=float("inf"),
            matched=False,
            total_in_bank=total,
        )

    embedding = np.array(reps[0]["embedding"])
    best_name: str | None = None
    best_distance = float("inf")

    for name, ref_emb in bank:
        d = _cosine_distance(embedding, ref_emb)
        if d < best_distance:
            best_distance = d
            best_name = name

    similarity_pct = (1 - best_distance) * 100
    matched = best_distance <= threshold

    return CompareResult(
        match_name=best_name,
        similarity_pct=similarity_pct,
        distance=best_distance,
        matched=matched,
        total_in_bank=total,
    )
