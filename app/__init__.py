"""
Pacote de reconhecimento facial.

Uso:
    from app import compare_image, load_face_bank
    from app import settings
"""

from app.config import settings
from app.recognition import compare_image, load_face_bank

__all__ = ["compare_image", "load_face_bank", "settings"]
