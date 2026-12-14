# Caddy para ECS: Caddyfile, certificado y web dentro de la imagen.
FROM caddy:2.10
COPY aws/caddy/Caddyfile /etc/caddy/Caddyfile
COPY caddy/certs/web.crt /certs/web.crt
COPY --chmod=600 caddy/certs/web.key /certs/web.key
COPY caddy/www /srv/www
