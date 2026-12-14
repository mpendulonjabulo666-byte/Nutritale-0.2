/**
 * DB-3: set up the Atlas TEST database. Dry run by default.
 *
 *   npx tsx apps/api/scripts/db-setup-test.ts           # dry run: prints the plan, connects to nothing
 *   npx tsx apps/api/scripts/db-setup-test.ts --write   # owner's yes needed first
 *
 * --write reads MONGODB_URI and MONGODB_DB from the environment or from
 * apps/api/.env (never committed). MONGODB_DB must be exactly 'nutritale_test'.
 * The connection string is never printed. Re-running is safe: collections are
 * created only if missing, indexes are idempotent and documents are upserted
 * by id. Undo: drop the 'nutritale_test' database in Atlas.
 */
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { assertTestDatabase, buildWritePlan, describePlan, TEST_DB } from '../src/db/testSetupPlan.js';

const write = process.argv.includes('--write');
const plan = buildWritePlan();

console.log(write ? 'MODE: WRITE' : 'MODE: DRY RUN (no connection is made)');
for (const line of describePlan(plan)) console.log(line);
const example = plan.collections.find((c) => c.name === 'ingredients')?.documents[0];
console.log('Example ingredient document:', JSON.stringify(example));

if (!write) {
  const envFile = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '.env');
  console.log(`Env file apps/api/.env present: ${existsSync(envFile) ? 'yes' : 'no'} (not read in a dry run)`);
  console.log(`Nothing was written. To write, the owner says yes, then: --write (target '${TEST_DB}' only).`);
  process.exit(0);
}

const envFile = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '.env');
if (existsSync(envFile)) process.loadEnvFile(envFile);
const uri = process.env.MONGODB_URI;
const dbName = assertTestDatabase(process.env.MONGODB_DB);
if (!uri) {
  console.error('MONGODB_URI is not set (apps/api/.env). Nothing was written.');
  process.exit(2);
}

const { MongoClient } = await import('mongodb');
const client = new MongoClient(uri, { serverSelectionTimeoutMS: 15000 });
try {
  await client.connect();
  const db = client.db(dbName);
  const existing = new Set((await db.listCollections({}, { nameOnly: true }).toArray()).map((c) => c.name));
  for (const c of plan.collections) {
    if (existing.has(c.name)) {
      await db.command({ collMod: c.name, validator: c.validator, validationLevel: 'strict' });
      console.log(`collection ${c.name}: existed, validator updated`);
    } else {
      await db.createCollection(c.name, { validator: c.validator, validationLevel: 'strict' });
      console.log(`collection ${c.name}: created`);
    }
    await db.collection(c.name).createIndex({ [c.uniqueIndex]: 1 }, { unique: true, name: `${c.uniqueIndex}_unique` });
    for (const doc of c.documents) {
      const key = doc[c.uniqueIndex];
      await db.collection(c.name).replaceOne({ [c.uniqueIndex]: key }, doc, { upsert: true });
    }
    const count = await db.collection(c.name).countDocuments();
    console.log(`collection ${c.name}: ${count} documents after write`);
  }
  console.log(`Done. Undo: drop the '${dbName}' database in Atlas.`);
} finally {
  await client.close();
}
