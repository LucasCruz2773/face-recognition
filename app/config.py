"""
Configurações do serviço de reconhecimento facial.
"""

from pathlib import Path

# Pasta padrão com imagens de referência (nome do arquivo = identidade)
DEFAULT_IMAGES_DIR = Path(__file__).resolve().parent.parent / "imagens"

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
    ):
        self.images_dir = Path(images_dir or DEFAULT_IMAGES_DIR)
        self.model = model or DEFAULT_MODEL
        self.threshold = threshold if threshold is not None else DEFAULT_THRESHOLD


settings = Settings()
