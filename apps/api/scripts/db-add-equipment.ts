/**
 * Add the equipment list to the Atlas TEST database. Dry run by default.
 *
 *   npx tsx apps/api/scripts/db-add-equipment.ts            # dry run (reads only)
 *   npx tsx apps/api/scripts/db-add-equipment.ts --write    # owner's yes needed first
 *
 * MONGODB_DB must be exactly 'nutritale_test'. Only missing ids are inserted.
 * The connection string is never printed.
 */
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { buildEquipmentDocuments } from '../src/db/equipmentPlan.js';
import { assertTestDatabase } from '../src/db/testSetupPlan.js';

const write = process.argv.includes('--write');
const documents = buildEquipmentDocuments();

const envFile = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '.env');
if (existsSync(envFile)) process.loadEnvFile(envFile);
const dbName = assertTestDatabase(process.env.MONGODB_DB);
const uri = process.env.MONGODB_URI;
if (!uri) {
  console.error('MONGODB_URI is not set (apps/api/.env). Nothing was written.');
  process.exit(2);
}

const { MongoClient } = await import('mongodb');
let client: InstanceType<typeof MongoClient> | undefined;
try {
  client = new MongoClient(uri, { serverSelectionTimeoutMS: 15000 });
  await client.connect();
  const db = client.db(dbName);
  if ((await db.listCollections({ name: 'equipment' }).toArray()).length === 0) {
    console.error("Collection 'equipment' is missing (run db-setup-test.ts). Nothing was written.");
    process.exitCode = 2;
  } else {
    const equipment = db.collection('equipment');
    const have = new Set((await equipment.distinct('id')) as string[]);
    const missing = documents.filter((d) => !have.has(d.id));
    console.log(`MODE: ${write ? 'WRITE' : 'DRY RUN'} on ${dbName}: ${have.size} stored, ${missing.length} to insert`);
    if (write && missing.length > 0) await equipment.insertMany(missing);
    const count = await equipment.countDocuments();
    console.log(write ? `Read back: ${count} equipment documents` : 'Nothing was written.');
    if (write && count !== documents.length) process.exitCode = 1;
  }
} catch (error) {
  console.error(`FAILED: ${error instanceof Error ? error.name : 'unknown error'}`);
  process.exitCode = 3;
} finally {
  await client?.close();
}
