"""
Configurações do serviço de reconhecimento facial.
"""

import os
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Carrega variáveis de um arquivo .env na raiz do projeto (antes de ler Settings)
try:
    from dotenv import load_dotenv

    load_dotenv(_PROJECT_ROOT / ".env")
except ImportError:
    pass

# Caminho relativo ao projeto para credenciais GCP (ex.: face_recog.json na raiz)
_creds_env = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
if _creds_env and not Path(_creds_env).is_absolute():
    _resolved = (_PROJECT_ROOT / _creds_env).resolve()
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = str(_resolved)

# Pasta padrão com imagens de referência (nome do arquivo = identidade)
# Usada quando GCS_BUCKET não está definido.
DEFAULT_IMAGES_DIR = Path(__file__).resolve().parent.parent / "imagens"

# Google Cloud Storage (opcional)
# GCS_BUCKET ou GOOGLE_CLOUD_STORAGE_BUCKET — se definido, referências vêm do bucket.
# GCS_PREFIX — prefixo dos objetos (ex.: "faces/")
DEFAULT_GCS_PREFIX = ""

# Modelo DeepFace (ArcFace costuma ter melhor precisão)
DEFAULT_MODEL = "ArcFace"

# Limiar de distância cosseno: abaixo disso considera "match" (menor = mais exigente)
DEFAULT_THRESHOLD = 0.35

# Extensões de imagem aceitas
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


class Settings:
    """Objeto de configuração reutilizável."""

    def __init__(
        self,
        images_dir: Path | str | None = None,
        model: str | None = None,
        threshold: float | None = None,
        gcs_bucket: str | None = None,
        gcs_prefix: str | None = None,
    ):
        self.images_dir = Path(images_dir or DEFAULT_IMAGES_DIR)
        self.model = model or DEFAULT_MODEL
        self.threshold = threshold if threshold is not None else DEFAULT_THRESHOLD
        self.gcs_bucket = (
            gcs_bucket
            or os.environ.get("GCS_BUCKET")
            or os.environ.get("GOOGLE_CLOUD_STORAGE_BUCKET")
            or ""
        ).strip()
        self.gcs_prefix = (gcs_prefix if gcs_prefix is not None else os.environ.get("GCS_PREFIX", DEFAULT_GCS_PREFIX) or "").strip()

    @property
    def use_gcs(self) -> bool:
        return bool(self.gcs_bucket)


settings = Settings()
