// Starts a real PostgreSQL server for local development, for machines without Docker.
// Data lives outside the project by default: a live database inside a synced folder
// (OneDrive, Dropbox) can be corrupted by the sync client.
import EmbeddedPostgres from "embedded-postgres";
import { existsSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";

const databaseDir = process.env.FIXIT_PGDATA ?? join(homedir(), ".fixit", "pgdata");
const port = Number(process.env.FIXIT_PGPORT ?? 5433);
const user = "fixit";
const password = "fixit"; // Local development only. The server listens on localhost.

const pg = new EmbeddedPostgres({
  databaseDir,
  user,
  password,
  port,
  persistent: true,
  initdbFlags: ["--encoding=UTF8", "--locale=C"],
  postgresFlags: ["-c", "listen_addresses=localhost"],
  onLog: () => {},
  onError: (message) => {
    const text = String(message ?? "");
    if (/FATAL|PANIC|could not/i.test(text)) console.error(text.trim());
  },
});

if (!existsSync(join(databaseDir, "PG_VERSION"))) {
  console.log(`Creating a database cluster in ${databaseDir}`);
  await pg.initialise();
}
await pg.start();

const client = pg.getPgClient("postgres", "localhost");
await client.connect();
for (const name of ["fixit", "fixit_test"]) {
  const { rowCount } = await client.query("SELECT 1 FROM pg_database WHERE datname = $1", [name]);
  if (!rowCount) await client.query(`CREATE DATABASE ${name}`);
}
const { rows } = await client.query("SHOW server_version");
await client.end();

console.log(`PostgreSQL ${rows[0].server_version} is ready on localhost:${port} (databases: fixit, fixit_test)`);
console.log("Press Ctrl+C to stop it.");

let stopping = false;
async function stop() {
  if (stopping) return;
  stopping = true;
  await pg.stop();
  process.exit(0);
}
process.on("SIGINT", stop);
process.on("SIGTERM", stop);
setInterval(() => {}, 1 << 30);
