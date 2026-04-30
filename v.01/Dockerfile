# 台水群管機器人 Dockerfile
# 使用 Python 3.11 官方映像檔

FROM python:3.11-slim

# 設定工作目錄
WORKDIR /app

# 設定環境變數
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    TZ=Asia/Taipei

# 安裝系統依賴
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libsqlite3-dev \
    && rm -rf /var/lib/apt/lists/*

# 複製並安裝 Python 依賴
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn

# 複製專案檔案
COPY bot/ ./bot/
COPY config/ ./config/
COPY assets/ ./assets/
COPY account/ ./assets/account/
COPY data/ ./data/
COPY logs/ ./logs/
COPY run.py .

# 建立必要的目錄
RUN mkdir -p /app/data /app/logs /app/assets/account

# 設定時區
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

# 執行命令
CMD ["python", "run.py"]