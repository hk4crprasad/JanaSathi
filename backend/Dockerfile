FROM python:3.12-slim
# OpenSSL 3.5 offers a post-quantum key share by default; its large TLS ClientHello is silently dropped on some
# cloud networks (seen on Azure: pip and Sarvam calls hang in the handshake). Classic X25519/P-256 works everywhere.
RUN printf 'openssl_conf = init\n[init]\nssl_conf = ssl\n[ssl]\nsystem_default = tls\n[tls]\nGroups = X25519:secp256r1:X448:secp384r1\n' > /etc/ssl/openssl-classic.cnf
ENV OPENSSL_CONF=/etc/ssl/openssl-classic.cnf
# WeasyPrint needs Pango + HarfBuzz for Odia shaping (package list from the WeasyPrint docs, Debian).
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b libharfbuzz-subset0 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt --no-cache-dir
COPY . .
RUN mkdir -p /data
# --proxy-headers: behind nginx the rate limiter must see the real client IP from X-Forwarded-For.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
