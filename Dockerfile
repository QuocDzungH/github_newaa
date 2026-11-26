# Ứng dụng Xếp lịch trực (SC-04) đóng gói Docker.
# Chạy:  docker compose up -d   rồi mở http://127.0.0.1:8501
# Dữ liệu (SQLite) nằm trong volume "sc04-data" -> /app/data/local; xóa volume thì app tạo lại dữ liệu giả lập.
FROM python:3.14-slim

ENV PYTHONUTF8=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    SC04_DB=/app/data/local/sc04.db

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY .streamlit ./.streamlit
COPY app ./app
COPY cli ./cli
COPY io_excel ./io_excel
COPY roster_core ./roster_core
COPY rulesets ./rulesets
COPY synthetic ./synthetic

RUN useradd --create-home --uid 10001 sc04 \
    && mkdir -p /app/data/local \
    && chown -R sc04:sc04 /app/data
USER sc04

VOLUME ["/app/data/local"]
EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=4).status == 200 else 1)"

# Trong container phải nghe 0.0.0.0 để Docker chuyển cổng vào được;
# docker-compose.yml chỉ mở cổng ở 127.0.0.1 của máy chủ, nên vẫn chỉ máy này truy cập được.
CMD ["streamlit", "run", "app/streamlit_app.py", \
     "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", \
     "--server.maxUploadSize=5", "--server.enableXsrfProtection=true", \
     "--browser.gatherUsageStats=false", "--theme.base=light"]
