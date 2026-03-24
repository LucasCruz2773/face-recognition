"""
App FastHTML: webcam + WebSocket; compara o rosto com imagens de referência.

Armazenamento:
  - Com GCS_BUCKET (e credenciais Google): referências no Google Cloud Storage.
  - Sem bucket: pasta local `imagens/` ao lado de api.py.

Na raiz do projeto:
    pipenv run python api.py
"""

import asyncio
import base64
import json
import tempfile
from pathlib import Path

from fasthtml.common import *
from starlette.requests import Request
from starlette.responses import FileResponse, RedirectResponse, Response
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

from app.config import ALLOWED_EXTENSIONS, settings
from app.recognition import compare_image, load_face_bank, load_face_bank_from_bytes

app, rt = fast_app(exts="ws")
STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Banco de rostos em memória (carregado uma vez)
_face_bank: list[tuple[str, list[float]]] | None = None


def get_bank():
    global _face_bank
    if _face_bank is None:
        if settings.use_gcs:
            from app.storage_gcs import download_all_face_bytes

            items = download_all_face_bytes(
                settings.gcs_bucket, settings.gcs_prefix
            )
            bank = load_face_bank_from_bytes(items, settings.model)
        else:
            bank = load_face_bank(settings.images_dir, settings.model)
        _face_bank = [(name, emb.tolist()) for name, emb in bank]
    return _face_bank


def compare_image_bytes(image_bytes: bytes) -> dict:
    """Compara imagem (bytes) com o banco e retorna dict com resultado."""
    import numpy as np
    bank_tuples = get_bank()
    bank = [(n, np.array(e)) for n, e in bank_tuples]
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        tmp.write(image_bytes)
        tmp_path = tmp.name
    try:
        result = compare_image(
            tmp_path,
            bank=bank,
            model=settings.model,
            threshold=settings.threshold,
        )
        return {
            "match_name": result.match_name,
            "similarity_pct": round(result.similarity_pct, 2),
            "distance": round(result.distance, 4),
            "matched": result.matched,
            "total_in_bank": result.total_in_bank,
        }
    finally:
        Path(tmp_path).unlink(missing_ok=True)


# Pasta imagens: absoluta em relação ao diretório onde está api.py (raiz do projeto)
IMAGENS_DIR = Path(__file__).resolve().parent / "imagens"


def _sanitize_filename(name: str) -> str:
    """Nome seguro para arquivo (apenas letras, números, hífen, underscore)."""
    if not name or not name.strip():
        return "imagem"
    s = "".join(c for c in name.strip() if c.isalnum() or c in " -_")
    return s.replace(" ", "_") or "imagem"


def _upload_page(msg: str = ""):
    """Renderiza a página de upload (mesmo padrão visual da página principal)."""
    content = Div(
        H2("Adicionar imagem de referência", cls="upload-title"),
        P(
            (
                "Envie uma foto e informe o nome (ex.: nome da pessoa). O arquivo será enviado ao bucket Google Cloud Storage e usado nas comparações."
                if settings.use_gcs
                else "Envie uma foto e informe o nome (ex.: nome da pessoa). O arquivo será salvo na pasta imagens e usado nas comparações."
            ),
            cls="upload-desc",
        ),
        Div(
            Form(
                Div(
                    Label("Nome (identidade)", Input(type="text", name="name", placeholder="Ex.: joao", required=True, cls="upload-input"), cls="upload-field"),
                ),
                Div(
                    Label("Imagem", Input(type="file", name="file", accept="image/*", required=True, cls="upload-input"), cls="upload-field"),
                ),
                Button("Enviar", type="submit", cls="upload-btn"),
                method="post",
                action="/upload",
                enctype="multipart/form-data",
                cls="upload-form",
            ),
            cls="upload-form-wrap",
        ),
        Div(msg, id="upload-msg", cls="upload-msg") if msg else None,
        P(A("← Voltar para webcam", href="/", cls="link-back"), cls="upload-back"),
        cls="page-upload",
        style="padding: 2rem 1rem; max-width: 100%;",
    )
    return content


@rt("/upload")
async def upload(request: Request, msg: str = ""):
    """GET: exibe formulário. POST: salva imagem na pasta imagens."""
    global _face_bank
    if request.method == "POST":
        try:
            form = await request.form()
            name = (form.get("name") or "").strip()
            file = form.get("file")
            if not file:
                return RedirectResponse("/upload?msg=Nenhum+arquivo+enviado.", status_code=302)
            filename = getattr(file, "filename", None) or ""
            if not filename:
                return RedirectResponse("/upload?msg=Nenhum+arquivo+enviado.", status_code=302)
            name = _sanitize_filename(name) or "imagem"
            ext = Path(filename).suffix.lower()
            if ext not in ALLOWED_EXTENSIONS:
                ext = ".jpg"
            content = await file.read()
            if settings.use_gcs:
                import mimetypes

                from app.storage_gcs import upload_face_image

                ct = mimetypes.guess_type(filename)[0] or "image/jpeg"
                obj = upload_face_image(
                    settings.gcs_bucket,
                    settings.gcs_prefix,
                    name,
                    ext,
                    content,
                    content_type=ct,
                )
                _face_bank = None
                from urllib.parse import quote

                return RedirectResponse(
                    "/upload?msg=" + quote(f"Enviado ao bucket: {obj}"),
                    status_code=302,
                )
            IMAGENS_DIR.mkdir(parents=True, exist_ok=True)
            path = IMAGENS_DIR / f"{name}{ext}"
            path.write_bytes(content)
            _face_bank = None
            from urllib.parse import quote
            return RedirectResponse("/upload?msg=" + quote(f"Salvo: {path.name}"), status_code=302)
        except Exception as e:
            from urllib.parse import quote
            return RedirectResponse("/upload?msg=Erro+" + quote(str(e))[:50], status_code=302)
    content = _upload_page(msg=msg)
    return (
        Link(rel="stylesheet", href="/static/styles.css"),
        Link(rel="preconnect", href="https://fonts.googleapis.com"),
        Link(rel="preconnect", href="https://fonts.gstatic.com", crossorigin=""),
        Link(
            rel="stylesheet",
            href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600&display=swap",
        ),
        Titled("Upload de imagem", content),
    )


@rt("/ref/{name}")
def ref_image(name: str):
    """Serve a imagem de referência pelo nome (sem extensão)."""
    from urllib.parse import unquote

    base = Path(unquote(name)).stem
    if settings.use_gcs:
        from app.storage_gcs import get_ref_bytes_and_type

        got = get_ref_bytes_and_type(settings.gcs_bucket, settings.gcs_prefix, base)
        if got:
            data, media_type = got
            return Response(content=data, media_type=media_type)
        return Response(status_code=404)
    for ext in ALLOWED_EXTENSIONS:
        path = settings.images_dir / f"{base}{ext}"
        if path.is_file():
            return FileResponse(path, media_type=None)
    return Response(status_code=404)


@rt("/")
def get():
    """Página principal: webcam + área de resultado (script em static/app.js)."""
    content = Div(
        H2("Reconhecimento facial", cls="page-title"),
        P(
            (
                "Permita o acesso à câmera. A cada 5 segundos um frame é enviado ao servidor para comparação com as imagens de referência no Google Cloud Storage."
                if settings.use_gcs
                else "Permita o acesso à câmera. A cada 5 segundos um frame é enviado ao servidor para comparação com as fotos da pasta imagens."
            ),
            cls="page-desc",
        ),
        P(
            A("+ Adicionar imagem de referência", href="/upload", cls="link-upload"),
            cls="page-actions",
        ),
        Div(
            Div(
                Div(
                    Video(id="video", autoplay=True, playsinline=True),
                    cls="video-wrap",
                ),
                Div(
                    Span(id="status"),
                    cls="status-wrap",
                ),
                cls="panel-video",
            ),
            Div(
                Div(
                    Div(
                        Div(cls="result-loading-spinner"),
                        Span("Analisando...", cls="result-loading-text"),
                        id="result-loading",
                        cls="result-loading",
                    ),
                    Div(id="result", cls="result-content"),
                    cls="result-card",
                ),
                Div(
                    Img(id="ref-img", src="", alt="Referência"),
                    id="ref-image",
                    cls="ref-image-wrap",
                ),
                cls="panel-result",
            ),
            cls="panels",
        ),
        Canvas(id="canvas", style="display:none;"),
        Script(src="/static/app.js"),
        cls="page-main",
        style="padding: 2rem 1rem; max-width: 100%;",
    )
    return (
        Link(rel="stylesheet", href="/static/styles.css"),
        Link(rel="preconnect", href="https://fonts.googleapis.com"),
        Link(rel="preconnect", href="https://fonts.gstatic.com", crossorigin=""),
        Link(
            rel="stylesheet",
            href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600&display=swap",
        ),
        Titled("Reconhecimento facial", content),
    )


@app.ws("/ws")
async def ws(data: dict, send, ws):
    """Recebe frame em base64 (data['image']), analisa e envia resultado em JSON (texto puro)."""
    def reply(obj):
        return ws.send_text(json.dumps(obj, ensure_ascii=False))

    # FastHTML injeta parâmetros pelo nome: 'data' = payload JSON do cliente
    if not data or not isinstance(data, dict):
        await reply({"error": "Nenhum dado recebido"})
        return
    b64 = data.get("image")
    if not b64:
        await reply({"error": "Campo 'image' (base64) ausente"})
        return
    try:
        image_bytes = base64.b64decode(b64)
    except Exception as e:
        await reply({"error": f"Base64 inválido: {e}"})
        return
    try:
        result = await asyncio.to_thread(compare_image_bytes, image_bytes)
        await reply({
            "match_name": result.get("match_name"),
            "similarity_pct": result.get("similarity_pct"),
            "distance": result.get("distance"),
            "matched": result.get("matched"),
            "total_in_bank": result.get("total_in_bank"),
        })
    except Exception as e:
        await reply({"error": str(e)})


if __name__ == "__main__":
    import os
    get_bank()  # Pré-carrega o banco ao iniciar
    # Em produção (PORT definido), desativa reload
    serve(reload=not os.environ.get("PORT"))
