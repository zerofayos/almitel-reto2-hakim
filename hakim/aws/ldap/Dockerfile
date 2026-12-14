# OpenLDAP de AlmiTel para ECS: lleva dentro el certificado y los usuarios,
# porque en Fargate no montamos volúmenes.
FROM vegardit/openldap:latest
COPY ldap/certs/server.crt ldap/certs/ca.crt /run/secrets/ldap/
COPY --chmod=600 ldap/certs/server.key /run/secrets/ldap/server.key
# Sustituye los usuarios de ejemplo de la imagen por los nuestros
COPY aws/ldap/init_org_entries.ldif /opt/ldifs/init_org_entries.ldif
