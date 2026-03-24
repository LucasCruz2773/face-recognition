# Reconhecimento facial (DeepFace + FastHTML)
# Build: docker build -t face-recog .
# Run:   docker run -p 8000:8000 -e PORT=8000 face-recog

FROM python:3.11-slim

# Dependências de sistema para OpenCV e libs usadas pelo TensorFlow/DeepFace
# libgl1 substitui libgl1-mesa-glx em Debian Bookworm/Trixie e posteriores
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Instala dependências (requirements-docker.txt: só pacotes raiz, sem UTF-16 do Windows)
COPY requirements-docker.txt .
RUN pip install --upgrade pip && pip install --no-cache-dir -r requirements-docker.txt

# Código da aplicação
COPY app/ ./app/
COPY static/ ./static/
COPY api.py .

# Pasta de imagens de referência (pode ser montada como volume em runtime)
RUN mkdir -p imagens

# FastHTML usa PORT do ambiente; padrão 5001, PaaS define PORT
ENV PORT=8000
EXPOSE 8000

# Pré-carrega o banco de rostos e sobe o servidor (sem reload em produção)
CMD ["python", "api.py"]
