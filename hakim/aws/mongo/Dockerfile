FROM mongo:8.2
COPY mongodb/mongo-keyfile /tmp/keyfile.orig
RUN mkdir -p /etc/mongo && cat /tmp/keyfile.orig > /etc/mongo/keyfile && rm /tmp/keyfile.orig \
 && chown 999:999 /etc/mongo/keyfile && chmod 400 /etc/mongo/keyfile
COPY aws/mongo/init-rs.js /docker-init/init-rs.js
