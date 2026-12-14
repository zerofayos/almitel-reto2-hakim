// Inicia el replica set rs0 (3 nodos en la misma tarea, puertos 27017-27019)
// y crea el usuario de Rocket.chat. Se puede lanzar varias veces sin romper nada.
const pw = process.env.RC_DB_PW;
try {
  rs.status();
  print("rs0 ya estaba iniciado");
} catch (e) {
  if (e.codeName !== "NotYetInitialized") throw e;
  rs.initiate({
    _id: "rs0",
    members: [
      { _id: 0, host: "localhost:27017", priority: 2 },
      { _id: 1, host: "localhost:27018" },
      { _id: 2, host: "localhost:27019" },
    ],
  });
}
let n = 0;
while (!db.hello().isWritablePrimary) {
  if (++n > 60) throw new Error("No hay PRIMARY después de 2 minutos");
  sleep(2000);
}
const rc = db.getSiblingDB("rocketchat");
if (!rc.getUser("rocketchat")) {
  rc.createUser({ user: "rocketchat", pwd: pw, roles: [{ role: "readWrite", db: "rocketchat" }] });
}
printjson(rs.status().members.map((m) => [m.name, m.stateStr]));
print("OK: replica set y usuario rocketchat listos");
