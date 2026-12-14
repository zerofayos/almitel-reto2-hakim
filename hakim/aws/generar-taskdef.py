#!/usr/bin/env python3
# Genera taskdef.json: una sola tarea Fargate con todo el bloque de Hakim.
# Los contenedores de una tarea Fargate comparten red, así que se hablan por localhost
# (en la VM lo hacían por la red Docker "almitel").
# Pide las contraseñas al ejecutarlo; taskdef.json las lleva dentro: no lo subas a GitHub.
import getpass, json, os, subprocess

cuenta = subprocess.check_output(
    ["aws", "sts", "get-caller-identity", "--query", "Account", "--output", "text"], text=True).strip()
region = os.environ.get("AWS_REGION", "us-east-1")
ecr = f"{cuenta}.dkr.ecr.{region}.amazonaws.com"
ca = open(os.path.expanduser("~/ca-almitel/ca.crt")).read()

lab = getpass.getpass("Contraseña de laboratorio (usuarios LDAP, admin LDAP, root de Mongo): ")
svc = getpass.getpass("Contraseña de svc-rocketchat [igual que la de laboratorio]: ") or lab
rcdb = getpass.getpass("Contraseña del usuario rocketchat de MongoDB [igual]: ") or lab
rcadmin = getpass.getpass("Contraseña de rcadmin en Rocket.chat (14+ caracteres y símbolo): ")

logs = lambda nombre: {"logDriver": "awslogs", "options": {
    "awslogs-group": "/ecs/almitel-hakim", "awslogs-region": region,
    "awslogs-stream-prefix": nombre, "awslogs-create-group": "true"}}
env = lambda d: [{"name": k, "value": str(v)} for k, v in d.items()]

def mongo(nombre, puerto, extra=None):
    c = {"name": nombre, "image": f"{ecr}/almitel-hakim-mongo:latest", "essential": True,
         "command": ["mongod", "--replSet", "rs0", "--bind_ip_all", "--keyFile", "/etc/mongo/keyfile",
                     "--port", str(puerto), "--wiredTigerCacheSizeGB", "0.25"],
         "logConfiguration": logs(nombre)}
    c.update(extra or {})
    return c

# Ajustes de Rocket.chat: los mismos que ponía configurar-ldap.py, pero por variables
# OVERWRITE_SETTING_*, así la tarea arranca ya configurada sin pasar por la web.
rc_ajustes = {
    "Show_Setup_Wizard": "completed",
    "Site_Name": "AlmiTel",
    "Accounts_TwoFactorAuthentication_By_Email_Enabled": "false",
    "Accounts_TwoFactorAuthentication_By_Email_Auto_Opt_In": "false",
    "LDAP_Enable": "true",
    "LDAP_Host": "localhost",
    "LDAP_Port": "636",
    "LDAP_Reconnect": "true",
    "LDAP_Login_Fallback": "true",
    "LDAP_Authentication": "true",
    "LDAP_Authentication_UserDN": "uid=svc-rocketchat,ou=TechnicalAccounts,ou=Users,dc=almitel,dc=lan",
    "LDAP_Authentication_Password": svc,
    "LDAP_Encryption": "ssl",
    "LDAP_CA_Cert": ca,
    "LDAP_Reject_Unauthorized": "true",
    "LDAP_Timeout": "60000",
    "LDAP_Connect_Timeout": "10000",
    "LDAP_Idle_Timeout": "10000",
    "LDAP_Find_User_After_Login": "true",
    "LDAP_BaseDN": "dc=almitel,dc=lan",
    "LDAP_User_Search_Filter": "(objectClass=inetOrgPerson)",
    "LDAP_User_Search_Scope": "sub",
    "LDAP_User_Search_Field": "uid",
    "LDAP_Group_Filter_Enable": "true",
    "LDAP_Group_Filter_ObjectClass": "groupOfNames",
    "LDAP_Group_Filter_Group_Id_Attribute": "cn",
    "LDAP_Group_Filter_Group_Member_Attribute": "member",
    "LDAP_Group_Filter_Group_Member_Format": "#{userdn}",
    "LDAP_Group_Filter_Group_Name": "chat-users",
    "LDAP_Username_Field": "uid",
    "LDAP_Email_Field": "mail",
    "LDAP_Name_Field": "cn",
}

contenedores = [
    {"name": "openldap", "image": f"{ecr}/almitel-hakim-ldap:latest", "essential": True,
     "environment": env({
         "LDAP_INIT_ORG_DN": "dc=almitel,dc=lan", "LDAP_INIT_ORG_NAME": "AlmiTel",
         "LDAP_INIT_ROOT_USER_DN": "cn=admin,dc=almitel,dc=lan", "LDAP_INIT_ROOT_USER_PW": lab,
         "LDAP_TLS_ENABLED": "true", "LDAP_LDAPS_ENABLED": "true", "LDAP_TLS_VERIFY_CLIENT": "never",
         # La contraseña de laboratorio tiene 7 caracteres y ningún símbolo
         "LDAP_INIT_PPOLICY_PW_MIN_LENGTH": "7", "LDAP_PPOLICY_PQCHECKER_RULE": "0|01010100",
         "LDAP_USERS_PW": lab, "LDAP_SVC_PW": svc}),
     "logConfiguration": logs("openldap")},
    mongo("mongo1", 27017, {"environment": env({
        "MONGO_INITDB_ROOT_USERNAME": "root", "MONGO_INITDB_ROOT_PASSWORD": lab})}),
    mongo("mongo2", 27018),
    mongo("mongo3", 27019),
    {"name": "mongo-init", "image": f"{ecr}/almitel-hakim-mongo:latest", "essential": False,
     "environment": env({"RC_DB_PW": rcdb, "ROOT_PW": lab}),
     "command": ["bash", "-c",
                 'until mongosh --quiet "mongodb://root:${ROOT_PW}@localhost:27017/admin?directConnection=true" '
                 '/docker-init/init-rs.js; do echo "MongoDB aún no está listo, reintento en 5 s"; sleep 5; done'],
     "dependsOn": [{"containerName": n, "condition": "START"} for n in ("mongo1", "mongo2", "mongo3")],
     "logConfiguration": logs("mongo-init")},
    {"name": "rocketchat", "image": f"{ecr}/almitel-hakim-rocketchat:8.5.0", "essential": True,
     "environment": env({
         "PORT": "3000", "DEPLOY_METHOD": "docker", "ROOT_URL": "https://chat.almitel.lan",
         "MONGO_URL": f"mongodb://rocketchat:{rcdb}@localhost:27017,localhost:27018,localhost:27019/rocketchat?replicaSet=rs0",
         "ADMIN_USERNAME": "rcadmin", "ADMIN_PASS": rcadmin, "ADMIN_EMAIL": "rcadmin@almitel.lan",
         **{"OVERWRITE_SETTING_" + k: v for k, v in rc_ajustes.items()}}),
     "dependsOn": [{"containerName": "mongo-init", "condition": "SUCCESS"},
                   {"containerName": "openldap", "condition": "START"}],
     "logConfiguration": logs("rocketchat")},
    {"name": "caddy", "image": f"{ecr}/almitel-hakim-caddy:latest", "essential": True,
     "portMappings": [{"containerPort": 80, "protocol": "tcp"}, {"containerPort": 443, "protocol": "tcp"}],
     "logConfiguration": logs("caddy")},
]

taskdef = {
    "family": "almitel-hakim",
    "requiresCompatibilities": ["FARGATE"],
    "networkMode": "awsvpc",
    "cpu": "2048", "memory": "4096",
    "runtimePlatform": {"cpuArchitecture": "X86_64", "operatingSystemFamily": "LINUX"},
    # En el Learner Lab solo se puede usar LabRole
    "executionRoleArn": f"arn:aws:iam::{cuenta}:role/LabRole",
    "taskRoleArn": f"arn:aws:iam::{cuenta}:role/LabRole",
    "containerDefinitions": contenedores,
}
with open("taskdef.json", "w") as f:
    json.dump(taskdef, f, indent=2, ensure_ascii=False)
os.chmod("taskdef.json", 0o600)
print("taskdef.json generado (lleva contraseñas: no lo subas a GitHub)")
