/**
 * Apply the current recipe validator (with the allergen list) to the existing
 * `recipes` collection in the TEST database. Dry run by default: it counts the
 * stored recipes that would fail. --write refuses if any would.
 */
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { recipeValidator } from '../src/db/recipeImportPlan.js';
import { assertTestDatabase } from '../src/db/testSetupPlan.js';

const write = process.argv.includes('--write');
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
  const total = await db.collection('recipes').countDocuments();
  const failing = await db.collection('recipes').countDocuments({ $nor: [recipeValidator] });
  console.log(`MODE: ${write ? 'WRITE' : 'DRY RUN'} on ${dbName}: ${total} recipes, ${failing} would fail the new validator`);
  if (write && failing === 0 && total > 0) {
    await db.command({ collMod: 'recipes', validator: recipeValidator, validationLevel: 'strict' });
    const info = await db.listCollections({ name: 'recipes' }).toArray();
    const applied = JSON.stringify((info[0] as { options?: object }).options).includes('gluten-cereals');
    console.log(`Read back: validator has the allergen list: ${applied}`);
    if (!applied) process.exitCode = 1;
  } else {
    console.log('Nothing was written.');
    if (failing > 0 || total === 0) process.exitCode = 1;
  }
} catch (error) {
  console.error(`FAILED: ${error instanceof Error ? error.name : 'unknown error'} code=${(error as { code?: number }).code ?? 'none'}`);
  process.exitCode = 3;
} finally {
  await client?.close();
}
