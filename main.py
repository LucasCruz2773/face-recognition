"""
CLI: compara uma imagem com o banco de rostos na pasta "imagens" e retorna com qual mais se parece.

Uso:
    python main.py caminho/para/imagem.jpg
    python main.py imagem.jpg --pasta ./minhas_fotos
"""

import argparse
import os
import sys
from pathlib import Path

# Permite rodar do diretório do projeto
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.config import DEFAULT_IMAGES_DIR
from app.recognition import compare_image, load_face_bank, load_face_bank_from_bytes


def main():
    parser = argparse.ArgumentParser(
        description="Compara uma imagem com as fotos da pasta de referência e retorna com qual mais se parece.",
        epilog="Exemplo: python main.py foto.jpg",
    )
    parser.add_argument(
        "imagem",
        type=Path,
        help="Caminho da imagem a comparar",
    )
    parser.add_argument(
        "--pasta",
        type=Path,
        default=DEFAULT_IMAGES_DIR,
        help=f"Pasta com imagens de referência (default: {DEFAULT_IMAGES_DIR}; ignorado se GCS_BUCKET estiver definido)",
    )
    parser.add_argument(
        "--bucket",
        type=str,
        default="",
        help="Nome do bucket GCS (sobrescreve GCS_BUCKET no ambiente; use com credenciais Google)",
    )
    parser.add_argument(
        "--gcs-prefix",
        type=str,
        default="",
        help="Prefixo dos objetos no bucket (default: variável GCS_PREFIX ou vazio)",
    )
    parser.add_argument(
        "--modelo",
        default="ArcFace",
        help="Modelo DeepFace (default: ArcFace)",
    )
    parser.add_argument(
        "--limiar",
        type=float,
        default=0.35,
        help="Limiar de distância para considerar match (default: 0.35)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Saída em JSON (para integração)",
    )
    args = parser.parse_args()

    if not args.imagem.exists():
        print(f"Erro: arquivo não encontrado: {args.imagem}", file=sys.stderr)
        sys.exit(1)

    bucket = (args.bucket or os.environ.get("GCS_BUCKET") or os.environ.get("GOOGLE_CLOUD_STORAGE_BUCKET") or "").strip()
    gcs_prefix = (args.gcs_prefix or os.environ.get("GCS_PREFIX") or "").strip()

    bank = None
    if bucket:
        from app.storage_gcs import download_all_face_bytes

        items = download_all_face_bytes(bucket, gcs_prefix)
        bank = load_face_bank_from_bytes(items, args.modelo)
    else:
        if not args.pasta.is_dir():
            print(f"Erro: pasta de referência não encontrada: {args.pasta}", file=sys.stderr)
            sys.exit(1)

    try:
        result = compare_image(
            args.imagem,
            images_dir=args.pasta if not bucket else None,
            bank=bank,
            model=args.modelo,
            threshold=args.limiar,
        )
    except RuntimeError as e:
        print(f"Erro: {e}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        import json
        out = {
            "match_name": result.match_name,
            "similarity_pct": round(result.similarity_pct, 2),
            "distance": round(result.distance, 4),
            "matched": result.matched,
            "total_in_bank": result.total_in_bank,
        }
        print(json.dumps(out, ensure_ascii=False))
        return

    # Saída legível
    if result.total_in_bank == 0:
        print("Nenhuma imagem de referência na pasta.")
        return

    print(f"Banco: {result.total_in_bank} rosto(s)")
    print(f"Mais parecido: {result.match_name or '(nenhum acima do limiar)'}")
    print(f"Similaridade: {result.similarity_pct:.1f}%")
    print(f"Distância: {result.distance:.4f}")
    print(f"Match (acima do limiar): {'Sim' if result.matched else 'Não'}")


if __name__ == "__main__":
    main()
