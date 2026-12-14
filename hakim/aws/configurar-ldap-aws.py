#!/usr/bin/env python3
# Configura la integración LDAP de Rocket.chat por su API REST.
# Así la configuración es reproducible y no depende de rellenar la web a mano.
# No guarda ninguna contraseña: las pide al ejecutarlo.
import getpass, hashlib, json, os, urllib.request, urllib.error

RC = "https://chat.almitel.lan"
CA = os.path.expanduser("~/ca-almitel/ca.crt")


def call(path, data=None, headers=None):
    req = urllib.request.Request(
        RC + path,
        method="POST" if data is not None else "GET",
        data=json.dumps(data).encode() if data is not None else None,
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read() or b"{}")
        except ValueError:
            return {"success": False, "http": e.code}


user = input("Usuario admin de Rocket.chat [rcadmin]: ").strip() or "rcadmin"
pw = getpass.getpass(f"Contraseña de {user}: ")
bind_pw = getpass.getpass("Contraseña de svc-rocketchat (LDAP): ")

login = call("/api/v1/login", {"user": user, "password": pw})
if login.get("status") != "success":
    raise SystemExit("Login fallido: " + json.dumps(login))
h = {
    "X-User-Id": login["data"]["userId"],
    "X-Auth-Token": login["data"]["authToken"],
    # Por si Rocket.chat pide confirmar la contraseña para cambiar ajustes
    "x-2fa-code": hashlib.sha256(pw.encode()).hexdigest(),
    "x-2fa-method": "password",
}

ajustes = {
    # Connection
    "LDAP_Server_Type": "",  # "" = Other (OpenLDAP)
    "LDAP_Host": "localhost",
    "LDAP_Port": 636,
    "LDAP_Reconnect": True,
    "LDAP_Login_Fallback": True,
    # Authentication (cuenta de servicio de solo lectura)
    "LDAP_Authentication": True,
    "LDAP_Authentication_UserDN": "uid=svc-rocketchat,ou=TechnicalAccounts,ou=Users,dc=almitel,dc=lan",
    "LDAP_Authentication_Password": bind_pw,
    # Encryption: LDAPS verificando el certificado con la CA propia
    "LDAP_Encryption": "ssl",
    "LDAP_CA_Cert": open(CA).read(),
    "LDAP_Reject_Unauthorized": True,
    # Timeouts
    "LDAP_Timeout": 60000,
    "LDAP_Connect_Timeout": 10000,
    "LDAP_Idle_Timeout": 10000,
    # User Search
    "LDAP_Find_User_After_Login": True,
    "LDAP_BaseDN": "dc=almitel,dc=lan",
    "LDAP_User_Search_Filter": "(objectClass=inetOrgPerson)",
    "LDAP_User_Search_Scope": "sub",
    "LDAP_User_Search_Field": "uid",
    # Group Filter: solo pueden entrar los miembros de chat-users
    "LDAP_Group_Filter_Enable": True,
    "LDAP_Group_Filter_ObjectClass": "groupOfNames",
    "LDAP_Group_Filter_Group_Id_Attribute": "cn",
    "LDAP_Group_Filter_Group_Member_Attribute": "member",
    "LDAP_Group_Filter_Group_Member_Format": "#{userdn}",
    "LDAP_Group_Filter_Group_Name": "chat-users",
    # Data Sync / Mapping
    "LDAP_Username_Field": "uid",
    "LDAP_Email_Field": "mail",
    "LDAP_Name_Field": "cn",
    # Se activa al final, con todo ya configurado
    "LDAP_Enable": True,
}

fallos = 0
for k, v in ajustes.items():
    r = call(f"/api/v1/settings/{k}", {"value": v}, h)
    ok = r.get("success") is True
    fallos += not ok
    print(("OK    " if ok else "FALLO ") + k + ("" if ok else "  -> " + json.dumps(r)))

print(f"\nAjustes con fallo: {fallos}")
print("Test Connection:", json.dumps(call("/api/v1/ldap.testConnection", {}, h)))
print("Test Search hakim:", json.dumps(call("/api/v1/ldap.testSearch", {"username": "hakim"}, h)))
