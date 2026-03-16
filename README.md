# Reconhecimento Facial

Compara uma **imagem** com as fotos na pasta **imagens** e retorna **com qual delas o rosto mais se parece** (nome + percentual de similaridade). Inclui **frontend com webcam**: a cada 5 segundos um frame é enviado via **WebSocket** ao backend, que analisa e exibe o resultado (FastHTML).

## Estrutura do projeto

```
face_recog/
├── api.py              # Servidor (webcam + WebSocket) — rode: python api.py
├── main.py             # CLI (comparar uma imagem)
├── static/
│   └── app.js          # Frontend: webcam + WebSocket
├── app/
│   ├── __init__.py
│   ├── config.py       # Configurações (pasta, modelo, limiar)
│   └── recognition.py  # Lógica: banco de rostos e comparação
├── imagens/            # Fotos de referência (nome do arquivo = identidade)
├── Pipfile
└── README.md
```

## Requisitos

- Python 3.11 ou 3.12 (TensorFlow/DeepFace não suportam 3.14)
- Pipenv

## Instalação

```bash
pipenv install
```

## Webcam (FastHTML + WebSocket)

Interface no navegador que abre a webcam e envia frames ao backend a cada 5 segundos; o servidor compara com a pasta `imagens` e devolve “com quem mais se parece” e a similaridade em %.

**Na raiz do projeto (pasta `face_recog`):**

```bash
pipenv run python api.py
```

O servidor sobe em **http://localhost:5001**. Permita o acesso à câmera; o resultado é atualizado a cada análise.

## Uso via CLI

Comparar uma imagem com a pasta `imagens` (padrão):

```bash
pipenv run python main.py caminho/para/foto.jpg
```

Opções:

- `--pasta DIR` – Pasta de referência (default: `imagens`)
- `--modelo ArcFace` – Modelo DeepFace (default: ArcFace)
- `--limiar 0.35` – Limiar de distância para considerar “match”
- `--json` – Saída em JSON (para scripts)

## Uso como biblioteca

```python
from app.recognition import compare_image, load_face_bank
from app.config import DEFAULT_IMAGES_DIR

result = compare_image("foto.jpg", images_dir=DEFAULT_IMAGES_DIR)
print(result.match_name, result.similarity_pct)

bank = load_face_bank("imagens", model="ArcFace")
result = compare_image("outra_foto.jpg", bank=bank)
```

## Configuração

Em `app/config.py`:

- `DEFAULT_IMAGES_DIR` – Pasta padrão de referência
- `DEFAULT_MODEL` – Modelo DeepFace (ex.: ArcFace, Facenet512)
- `DEFAULT_THRESHOLD` – Limiar de distância (menor = mais exigente)

## Modelos

Recomendados para precisão: **ArcFace** (padrão) e **Facenet512**. Na primeira execução o DeepFace baixa os pesos do modelo.

---

## Deploy com Docker

O projeto está pronto para subir online usando **Docker**. A imagem inclui Python 3.11, DeepFace e todas as dependências.

### Build e execução local

```bash
docker build -t face-recog .
docker run -p 8000:8000 -e PORT=8000 face-recog
```

Acesse **http://localhost:8000**. A pasta `imagens` dentro do container começa vazia; para usar fotos de referência, monte um volume:

```bash
# Linux / macOS / Git Bash
docker run -p 8000:8000 -e PORT=8000 -v "$(pwd)/imagens:/app/imagens" face-recog

# Windows (PowerShell)
docker run -p 8000:8000 -e PORT=8000 -v "${PWD}/imagens:/app/imagens" face-recog
```

### Deploy em nuvem (Railway, Render, Fly.io, etc.)

1. **Coloque o projeto em um repositório Git** (GitHub, GitLab).
2. **Conecte o repositório** ao serviço de sua escolha e configure:
   - **Build**: Docker (use o `Dockerfile` na raiz).
   - **Porta**: o app usa a variável de ambiente `PORT`; a maioria dos PaaS define isso automaticamente.
3. **Imagens de referência**: em geral a pasta `imagens` no container é efêmera. Para persistir fotos:
   - **Railway / Render**: use um volume persistente apontando para `/app/imagens`, ou
   - **Fly.io**: `fly volumes create imagens_data` e monte em `/app/imagens`.
4. O **primeiro start** pode demorar (download dos pesos do DeepFace); depois fica mais rápido.

### Arquivos de deploy

- **`Dockerfile`** – imagem Python 3.11 com dependências de sistema (OpenCV, etc.) e `pip install -r requirements.txt`.
- **`requirements.txt`** – gerado com `pipenv requirements`; use para instalação fora do Pipenv.
- **`.dockerignore`** – reduz o contexto do build (ignora `.git`, `venv`, etc.).
