# Reconhecimento Facial

Compara uma **imagem** com um **banco de rostos** (pasta local `imagens/` **ou** objetos em um **bucket Google Cloud Storage**) e retorna **com qual mais se parece** (nome + percentual de similaridade). Inclui **frontend com webcam**: a cada 5 segundos um frame é enviado via **WebSocket** ao backend, que analisa e exibe o resultado (FastHTML).

## Estrutura do projeto

```
face_recog/
├── api.py              # Servidor (webcam + WebSocket) — rode: python api.py
├── main.py             # CLI (comparar uma imagem)
├── static/
│   └── app.js          # Frontend: webcam + WebSocket
├── app/
│   ├── __init__.py
│   ├── config.py       # Configurações (pasta, GCS, modelo, limiar)
│   ├── recognition.py  # Lógica: banco de rostos e comparação
│   └── storage_gcs.py  # Leitura/escrita de imagens no Google Cloud Storage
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

## Google Cloud Storage (opcional)

Se **`GCS_BUCKET`** (ou `GOOGLE_CLOUD_STORAGE_BUCKET`) estiver definido no ambiente, o app **não usa** a pasta `imagens/` local: lista, baixa e envia referências pelo bucket.

| Variável | Descrição |
|----------|-----------|
| `GCS_BUCKET` | Nome do bucket (ex.: `meu-projeto-faces`) |
| `GCS_PREFIX` | Prefixo dos objetos (ex.: `referencias/` — deve terminar com `/` ou será normalizado) |

**Autenticação (ADC):**

1. Crie uma **conta de serviço** no GCP com permissões no bucket, por exemplo **Storage Object Admin** (ou leitura + escrita conforme o caso).
2. Baixe a chave JSON e defina:
   ```bash
   set GOOGLE_APPLICATION_CREDENTIALS=C:\caminho\para\chave.json
   ```
   No Linux/macOS: `export GOOGLE_APPLICATION_CREDENTIALS=/caminho/chave.json`

**Objetos no bucket:** um arquivo por identidade; o **nome do arquivo (sem extensão)** é o identificador usado no match (mesma regra da pasta `imagens/`). Extensões aceitas: `.jpg`, `.jpeg`, `.png`, `.bmp`, `.webp`.

**CLI com bucket:**

```bash
pipenv run python main.py foto.jpg --bucket meu-bucket --gcs-prefix faces/
```

Ou use só as variáveis de ambiente `GCS_BUCKET` e `GCS_PREFIX` (sem `--bucket`).

**Docker / PaaS:** monte o JSON da conta de serviço (ou use Workload Identity) e defina `GCS_BUCKET`, `GCS_PREFIX` e `GOOGLE_APPLICATION_CREDENTIALS` apontando para o arquivo dentro do container.

---

## Configuração

Em `app/config.py`:

- `DEFAULT_IMAGES_DIR` – Pasta padrão de referência (modo local, sem `GCS_BUCKET`)
- `DEFAULT_MODEL` – Modelo DeepFace (ex.: ArcFace, Facenet512)
- `DEFAULT_THRESHOLD` – Limiar de distância (menor = mais exigente)

Variáveis de ambiente sobrescrevem o bucket/prefixo (veja seção GCS acima).

## Modelos

Recomendados para precisão: **ArcFace** (padrão) e **Facenet512**. Na primeira execução o DeepFace baixa os pesos do modelo.

---

## Deploy com Docker

O projeto está pronto para subir online usando **Docker**. A imagem inclui Python 3.11, DeepFace e todas as dependências.

### Docker Compose (recomendado)

Na raiz do projeto, com `.env` e `face_recog.json` configurados:

```bash
docker compose up --build
```

Abra **http://localhost:8000**. O `docker-compose.yml`:

- Carrega variáveis do **`.env`**
- Define **`GOOGLE_APPLICATION_CREDENTIALS=/secrets/face_recog.json`** dentro do container
- Monta **`./face_recog.json`** nesse caminho (somente leitura)
- Monta **`./imagens`** em `/app/imagens` (útil se **não** usar GCS)

Sem GCS: deixe `GCS_BUCKET` vazio no `.env` e use fotos em `imagens/`. Se não usar GCP, pode remover o volume do `face_recog.json` no `docker-compose.yml` para não exigir o arquivo.

### Build e execução manual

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
3. **Imagens de referência**:
   - **Com GCS:** defina `GCS_BUCKET`, `GCS_PREFIX` e credenciais (`GOOGLE_APPLICATION_CREDENTIALS`); não precisa de volume para fotos.
   - **Só disco local:** a pasta `imagens` no container é efêmera; use volume persistente em `/app/imagens` (Railway/Render/Fly.io).
4. O **primeiro start** pode demorar (download dos pesos do DeepFace); depois fica mais rápido.

### Arquivos de deploy

- **`Dockerfile`** – imagem Python 3.11 com dependências de sistema (OpenCV, etc.) e `pip install -r requirements-docker.txt` (lista mínima do Pipfile, evita `requirements.txt` em UTF-16 do Windows).
- **`requirements-docker.txt`** – pacotes raiz para o build Docker (mantenha em UTF-8 / LF).
- **`requirements.txt`** – opcional, gerado com `pipenv requirements` (no PowerShell use `Out-File -Encoding utf8`; sem a linha `-i ...`).
- **`.dockerignore`** – reduz o contexto do build (ignora `.git`, `venv`, etc.).
