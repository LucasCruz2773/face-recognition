"""
Integração com Google Cloud Storage para imagens de referência.

Configure:
  GCS_BUCKET   – nome do bucket (obrigatório para usar GCS)
  GCS_PREFIX     – prefixo opcional dos objetos (ex.: "faces/" ou "referencias/")

Autenticação: Application Default Credentials (ADC), por exemplo:
  GOOGLE_APPLICATION_CREDENTIALS=/caminho/para/service-account.json
"""

from __future__ import annotations

from pathlib import PurePosixPath

from app.config import ALLOWED_EXTENSIONS


def _client():
    from google.cloud import storage

    return storage.Client()


def _normalize_prefix(prefix: str | None) -> str:
    if not prefix:
        return ""
    p = prefix.strip().replace("\\", "/")
    if p and not p.endswith("/"):
        p += "/"
    return p


def list_face_blobs(bucket_name: str, prefix: str = "") -> list[tuple[str, str]]:
    """
    Lista blobs de imagem no bucket.

    Returns:
        Lista de (nome_sem_extensão, nome_completo_do_objeto_no_bucket).
    """
    prefix = _normalize_prefix(prefix)
    client = _client()
    bucket = client.bucket(bucket_name)
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for blob in client.list_blobs(bucket, prefix=prefix or None):
        name = blob.name
        if not name or name.endswith("/"):
            continue
        ext = PurePosixPath(name).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            continue
        stem = PurePosixPath(name).stem
        if not stem:
            continue
        # Um stem por extensão: mantém o primeiro encontrado
        key = stem.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append((stem, name))
    out.sort(key=lambda x: x[0].lower())
    return out


def download_all_face_bytes(
    bucket_name: str, prefix: str = ""
) -> list[tuple[str, bytes, str]]:
    """
    Baixa todas as imagens de referência do bucket.

    Returns:
        Lista de (nome_sem_extensão, bytes, extensão_com_ponto, ex. ".jpg").
    """
    out: list[tuple[str, bytes, str]] = []
    for stem, object_name in list_face_blobs(bucket_name, prefix):
        ext = PurePosixPath(object_name).suffix.lower() or ".jpg"
        data = download_blob(bucket_name, object_name)
        out.append((stem, data, ext))
    return out


def download_blob(bucket_name: str, object_name: str) -> bytes:
    client = _client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(object_name)
    return blob.download_as_bytes()


def upload_face_image(
    bucket_name: str,
    prefix: str,
    stem_name: str,
    ext: str,
    data: bytes,
    content_type: str | None = None,
) -> str:
    """Faz upload da imagem. Retorna o nome do objeto criado."""
    prefix = _normalize_prefix(prefix)
    ext = ext if ext.startswith(".") else f".{ext}"
    object_name = f"{prefix}{stem_name}{ext}"
    client = _client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(object_name)
    blob.upload_from_string(data, content_type=content_type or "application/octet-stream")
    return object_name


def find_blob_for_stem(bucket_name: str, prefix: str, stem: str) -> tuple[str, str] | None:
    """
    Encontra um objeto cuja base do nome (sem extensão) coincide com stem.

    Returns:
        (object_name, content_type) ou None.
    """
    prefix = _normalize_prefix(prefix)
    client = _client()
    bucket = client.bucket(bucket_name)
    stem_lower = stem.lower()
    for blob in client.list_blobs(bucket, prefix=prefix or None):
        if not blob.name or blob.name.endswith("/"):
            continue
        ext = PurePosixPath(blob.name).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            continue
        if PurePosixPath(blob.name).stem.lower() == stem_lower:
            ct = blob.content_type or "image/jpeg"
            return (blob.name, ct)
    return None


def get_ref_bytes_and_type(bucket_name: str, prefix: str, stem: str) -> tuple[bytes, str] | None:
    found = find_blob_for_stem(bucket_name, prefix, stem)
    if not found:
        return None
    object_name, content_type = found
    data = download_blob(bucket_name, object_name)
    return (data, content_type)
