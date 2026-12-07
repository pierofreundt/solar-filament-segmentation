# Interfaz de Filum servida por nginx, que además reenvía las rutas /api al backend.
FROM nginx:stable-alpine
COPY plataforma/nginx.conf /etc/nginx/conf.d/default.conf
COPY plataforma/frontend/ /usr/share/nginx/html/
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1
