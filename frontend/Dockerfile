FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
# Toda la carpeta: cada sección vive en su propia subcarpeta (ver .dockerignore).
COPY . /usr/share/nginx/html/
RUN rm /usr/share/nginx/html/nginx.conf
