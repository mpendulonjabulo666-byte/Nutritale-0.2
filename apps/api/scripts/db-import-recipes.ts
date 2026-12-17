/**
 * DB-4: import the legacy recipes into the Atlas TEST database. Dry run by default.
 *
 *   python3 -I tools/legacy_recipes.py /path/to/nutritale/data > .agent-tmp/legacy.json
 *   npx tsx apps/api/scripts/db-import-recipes.ts .agent-tmp/legacy.json <legacy commit> <YYYY-MM-DD>
 *   ... add --write after the owner's yes
 *
 * MONGODB_DB must be exactly 'nutritale_test'. The connection string is never
 * printed. It refuses to run if the `recipes` collection already exists, so it
 * cannot overwrite anything. Undo: drop that collection.
 */
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { buildRecipeDocuments, recipeValidator } from '../src/db/recipeImportPlan.js';
import { assertTestDatabase, TEST_DB } from '../src/db/testSetupPlan.js';

const write = process.argv.includes('--write');
const [file, commit, date] = process.argv.slice(2).filter((a) => a !== '--write');
if (!file || !commit || !date) {
  console.error('usage: db-import-recipes.ts <recipes.json> <legacy commit> <YYYY-MM-DD> [--write]');
  process.exit(2);
}

const documents = buildRecipeDocuments(JSON.parse(readFileSync(file, 'utf8')), { commit, date });
const lines = documents.flatMap((d) => d.ingredients);
console.log(`MODE: ${write ? 'WRITE' : 'DRY RUN (no connection is made)'}`);
console.log(`Target: ${TEST_DB}.recipes, ${documents.length} documents, all verified: false`);
console.log(`Allergens null (unknown): ${documents.filter((d) => d.allergens === null).length}`);
console.log(`Ingredient lines: ${lines.length}, without a catalogue id: ${lines.filter((l) => !l.ingredientId).length}`);
if (!write) {
  console.log('Nothing was written.');
  process.exit(0);
}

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
  if ((await db.listCollections({ name: 'recipes' }).toArray()).length > 0) {
    console.error("Collection 'recipes' already exists. Nothing was written.");
    process.exitCode = 2;
  } else {
    await db.createCollection('recipes', { validator: recipeValidator, validationLevel: 'strict' });
    const recipes = db.collection('recipes');
    await recipes.createIndex({ id: 1 }, { unique: true, name: 'id_unique' });
    await recipes.insertMany(documents);
    console.log(`Read back: ${await recipes.countDocuments()} documents`);
    console.log(`Read back verified true: ${await recipes.countDocuments({ verified: true })}`);
  }
} catch (error) {
  // The message can contain host names, so only the error name is printed.
  console.error(`FAILED: ${error instanceof Error ? error.name : 'unknown error'}`);
  process.exitCode = 3;
} finally {
  await client?.close();
}
