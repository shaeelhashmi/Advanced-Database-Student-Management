#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
COMPOSE_FILE="${SCRIPT_DIR}/docker-compose.yml"
EVIDENCE_DIR="${ROOT_DIR}/evidence/cluster"

mkdir -p "${EVIDENCE_DIR}"

echo "==> Starting config servers and shard servers..."
docker compose -f "${COMPOSE_FILE}" up -d cfg1 cfg2 cfg3 shard1 shard2

wait_for_port() {
  local container="$1"
  local port="$2"
  echo "Waiting for ${container} on localhost:${port}..."
  for i in $(seq 1 30); do
    if docker exec "${container}" mongosh --host 127.0.0.1 --port "${port}" --quiet --eval "db.runCommand({ ping: 1 }).ok" 2>/dev/null | grep -q "1"; then
      return 0
    fi
    sleep 1
  done
  echo "ERROR: ${container} on port ${port} did not become ready in time." >&2
  return 1
}

wait_for_port "mongo-cfg1" 27019
wait_for_port "mongo-cfg2" 27020
wait_for_port "mongo-cfg3" 27021
wait_for_port "mongo-shard1" 27018
wait_for_port "mongo-shard2" 27022

echo "==> Initiating cfgRS (if needed)..."
docker exec mongo-cfg1 mongosh --host 127.0.0.1 --port 27019 --quiet --eval '
try {
  const s = rs.status();
  if (s.ok === 1) { print("cfgRS already initiated"); }
} catch (e) {
  printjson(rs.initiate({
    _id: "cfgRS",
    configsvr: true,
    members: [
      { _id: 0, host: "localhost:27019" },
      { _id: 1, host: "localhost:27020" },
      { _id: 2, host: "localhost:27021" }
    ]
  }));
}
'

echo "==> Initiating shard1RS (if needed)..."
docker exec mongo-shard1 mongosh --host 127.0.0.1 --port 27018 --quiet --eval '
try {
  const s = rs.status();
  if (s.ok === 1) { print("shard1RS already initiated"); }
} catch (e) {
  printjson(rs.initiate({
    _id: "shard1RS",
    members: [{ _id: 0, host: "localhost:27018" }]
  }));
}
'

echo "==> Initiating shard2RS (if needed)..."
docker exec mongo-shard2 mongosh --host 127.0.0.1 --port 27022 --quiet --eval '
try {
  const s = rs.status();
  if (s.ok === 1) { print("shard2RS already initiated"); }
} catch (e) {
  printjson(rs.initiate({
    _id: "shard2RS",
    members: [{ _id: 0, host: "localhost:27022" }]
  }));
}
'

wait_for_primary() {
  local container="$1"
  local port="$2"
  local name="$3"
  echo "Waiting for PRIMARY in ${name}..."
  for i in $(seq 1 30); do
    if docker exec "${container}" mongosh --host 127.0.0.1 --port "${port}" --quiet --eval 'rs.status().members.some(m => m.stateStr === "PRIMARY")' 2>/dev/null | grep -q "true"; then
      return 0
    fi
    sleep 1
  done
  echo "ERROR: ${name} did not elect a PRIMARY in time." >&2
  return 1
}

wait_for_primary "mongo-cfg1" 27019 "cfgRS"
wait_for_primary "mongo-shard1" 27018 "shard1RS"
wait_for_primary "mongo-shard2" 27022 "shard2RS"

echo "==> Starting mongos router..."
docker compose -f "${COMPOSE_FILE}" up -d mongos
wait_for_port "mongo-mongos" 27017

echo "==> Adding shards, enabling sharding, and sharding UniversityDB.students..."
docker exec mongo-mongos mongosh --host 127.0.0.1 --port 27017 --quiet --eval '
const shards = db.adminCommand({ listShards: 1 }).shards.map(s => s._id);
if (!shards.includes("shard1RS")) {
  printjson(sh.addShard("shard1RS/localhost:27018"));
} else {
  print("shard1RS already added");
}
if (!shards.includes("shard2RS")) {
  printjson(sh.addShard("shard2RS/localhost:27022"));
} else {
  print("shard2RS already added");
}

sh.enableSharding("UniversityDB");
const udb = db.getSiblingDB("UniversityDB");
udb.students.createIndex({ studentId: "hashed" });
const existingColl = db.getSiblingDB("config").collections.findOne({ _id: "UniversityDB.students" });
if (!existingColl) {
  printjson(sh.shardCollection("UniversityDB.students", { studentId: "hashed" }));
} else {
  print("UniversityDB.students already sharded");
}

const currentCount = udb.students.countDocuments();
if (currentCount === 0) {
  const docs = [];
  for (let i = 1; i <= 1000; i++) {
    docs.push({
      studentId: i,
      name: "Student " + i,
      department: i % 2 === 0 ? "CS" : "SE",
      semester: (i % 8) + 1,
      email: "student" + i + "@example.edu",
      cgpa: Number((2 + Math.random() * 2).toFixed(2))
    });
  }
  udb.students.insertMany(docs);
  print("Inserted 1000 student records.");
} else {
  print("Skipping seed: UniversityDB.students already has " + currentCount + " documents.");
}
'

echo "==> Capturing cluster verification outputs..."
docker exec mongo-cfg1 mongosh --host 127.0.0.1 --port 27019 --quiet --eval 'rs.status()' > "${EVIDENCE_DIR}/cfgRS_status.txt"
docker exec mongo-shard1 mongosh --host 127.0.0.1 --port 27018 --quiet --eval 'rs.status()' > "${EVIDENCE_DIR}/shard1RS_status.txt"
docker exec mongo-shard2 mongosh --host 127.0.0.1 --port 27022 --quiet --eval 'rs.status()' > "${EVIDENCE_DIR}/shard2RS_status.txt"
docker exec mongo-mongos mongosh --host 127.0.0.1 --port 27017 --quiet --eval 'sh.status()' > "${EVIDENCE_DIR}/sh_status.txt"
docker exec mongo-mongos mongosh --host 127.0.0.1 --port 27017 --quiet --eval 'db.getSiblingDB("UniversityDB").students.getShardDistribution()' > "${EVIDENCE_DIR}/shard_distribution.txt"

echo "==> Cluster initialization and verification complete."

