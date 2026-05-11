FROM postgres:15-bookworm

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y \
    python3.11 \
    python3.11-venv \
    python3.11-dev \
    python3-pip \
    gcc \
    libpq-dev \
    curl \
    git \
    locales \
    && rm -rf /var/lib/apt/lists/* \
    && sed -i '/en_US.UTF-8/s/^# //g' /etc/locale.gen \
    && locale-gen en_US.UTF-8

RUN update-alternatives --install /usr/bin/python3 python3 /usr/bin/python3.11 1 && \
    update-alternatives --install /usr/bin/python python /usr/bin/python3.11 1

WORKDIR /app

COPY requirements.txt .
RUN pip3 install --no-cache-dir --break-system-packages -r requirements.txt

COPY . .

RUN echo "DATABASE_URL=postgres://invoice_user:invoice_password@127.0.0.1:5432/invoice_db" > /app/.env && \
    echo "DEBUG=1" >> /app/.env && \
    echo "SECRET_KEY=django-insecure-invoice-secret-key-for-dev-12345" >> /app/.env && \
    echo "ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0" >> /app/.env

RUN chmod +x /app/startup.sh
RUN mkdir -p /app/media /app/staticfiles /var/log/postgresql
RUN chown postgres:postgres /var/log/postgresql

RUN git init && \
    git config user.email "docker@localhost" && \
    git config user.name "Docker Build" && \
    git add -A && \
    git commit -m "baseline"

EXPOSE 8000

CMD ["/app/startup.sh"]
