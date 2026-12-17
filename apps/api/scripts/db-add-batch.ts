/**
 * Job 5 data-builder: load one checked batch into the Atlas TEST database.
 * Dry run by default.
 *
 *   npx tsx apps/api/scripts/db-add-batch.ts <checked.json> <batch name> [--write]
 *
 * <checked.json> is the output of tools/recipe_validator.py. It only inserts;
 * it refuses if any recipe id or title is already stored. MONGODB_DB must be
 * exactly 'nutritale_test'. The connection string is never printed.
 */
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { seedCatalogue } from '../../../packages/catalogue-search/src/index.js';
import { buildAdditionDocuments, buildCatalogueDocuments } from '../src/db/catalogueExpansionPlan.js';
import { buildDraftedDocuments } from '../src/db/draftedRecipePlan.js';
import { assertTestDatabase } from '../src/db/testSetupPlan.js';

const write = process.argv.includes('--write');
const [input, batch] = process.argv.slice(2).filter((a) => !a.startsWith('--'));
if (!input || !batch) {
  console.error('usage: db-add-batch.ts <checked.json> <batch name> [--write]');
  process.exit(2);
}

const categories = new Map([...seedCatalogue, ...buildCatalogueDocuments(), ...buildAdditionDocuments()].map((e) => [e.id, e.category]));
const checked = JSON.parse(readFileSync(input, 'utf8')) as { passed: Parameters<typeof buildDraftedDocuments>[0] };
const documents = buildDraftedDocuments(checked.passed, categories, batch, new Date().toISOString().slice(0, 10));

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
  const recipes = db.collection('recipes');
  const ingredients = db.collection('ingredients');
  const stored = await recipes.find({}, { projection: { id: 1, title: 1 } }).toArray();
  const taken = new Set(stored.flatMap((r) => [r.id as string, String(r.title).toLowerCase()]));
  const clashes = documents.filter((d) => taken.has(d.id) || taken.has(d.title.toLowerCase())).map((d) => d.id);
  const have = new Set((await ingredients.distinct('id')) as string[]);
  const orphans = documents.flatMap((d) => d.ingredients.map((i) => i.ingredientId)).filter((id) => !have.has(id));
  console.log(`MODE: ${write ? 'WRITE' : 'DRY RUN'} on ${dbName}: ${stored.length} recipes stored, ${documents.length} to add, ` +
    `${clashes.length} clashes, ${orphans.length} ingredient ids not stored`);
  if (clashes.length > 0 || orphans.length > 0 || documents.length === 0) {
    console.error(`Checks failed. Nothing was written. ${clashes.slice(0, 10).join(', ')}`);
    process.exitCode = 1;
  } else if (write) {
    await recipes.insertMany(documents);
    const count = await recipes.countDocuments();
    console.log(`Read back: ${count} recipes, ${await ingredients.countDocuments()} ingredients, ` +
      `${await recipes.countDocuments({ verified: true })} recipes verified true, ` +
      `${await recipes.countDocuments({ allergens: null })} with unknown allergens`);
    if (count !== stored.length + documents.length) process.exitCode = 1;
  } else {
    console.log('Nothing was written.');
  }
} catch (error) {
  console.error(`FAILED: ${error instanceof Error ? error.name : 'unknown error'} code=${(error as { code?: number }).code ?? 'none'}`);
  process.exitCode = 3;
} finally {
  await client?.close();
}
