/**
 * DB-5: add the proposed ingredients to the Atlas TEST catalogue and set the
 * ingredient ids on recipe lines. Dry run by default (reads Atlas, writes nothing).
 *
 *   npx tsx apps/api/scripts/db-expand-catalogue.ts            # dry run
 *   npx tsx apps/api/scripts/db-expand-catalogue.ts --write    # owner's yes needed first
 *
 * MONGODB_DB must be exactly 'nutritale_test'. The connection string is never
 * printed. It inserts missing ingredients and sets line ids on unverified recipes
 * to what the current map says, so re-running changes nothing. Undo: restore the backup taken before the write.
 */
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { buildCatalogueDocuments } from '../src/db/catalogueExpansionPlan.js';
import { missingCollections, planLineUpdates, readBackProblems, type Line, type StoredRecipe } from '../src/db/catalogueUpdate.js';
import { assertTestDatabase } from '../src/db/testSetupPlan.js';

const write = process.argv.includes('--write');
const entries = buildCatalogueDocuments();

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
  const ingredients = db.collection('ingredients');
  const recipes = db.collection('recipes');

  const names = (await db.listCollections({}, { nameOnly: true }).toArray()).map((c) => c.name);
  const absent = missingCollections(names, ['ingredients', 'recipes']);
  if (absent.length > 0) throw Object.assign(new Error(), { name: `missing collection ${absent.join(', ')}` });

  const have = new Set((await ingredients.distinct('id')) as string[]);
  const missing = entries.filter((e) => !have.has(e.id));
  const stored = (await recipes.find().toArray()) as unknown as (StoredRecipe & { _id: never })[];
  const { updates, filled, changed } = planLineUpdates(stored);

  console.log(`MODE: ${write ? 'WRITE' : 'DRY RUN'} on ${dbName}`);
  console.log(`Ingredients: ${have.size} stored, ${missing.length} to insert`);
  console.log(`Recipes: ${stored.length} stored, ${updates.length} to update, ${filled} lines to get an id, ${changed} lines to change id`);

  if (write) {
    if (missing.length > 0) await ingredients.insertMany(missing);
    for (const u of updates) await recipes.updateOne({ _id: u.recipe._id }, { $set: { ingredients: u.after } });
    const known = new Set((await ingredients.distinct('id')) as string[]);
    const all = (await recipes.find().toArray()).flatMap((r) => r.ingredients as Line[]);
    const verified = await ingredients.countDocuments({ verified: true });
    const orphans = all.filter((l) => l.ingredientId && !known.has(l.ingredientId)).length;
    console.log(`Read back: ${known.size} ingredients, ${verified} verified true`);
    console.log(`Read back: ${await recipes.countDocuments()} recipes, ${all.length} lines`);
    console.log(`Read back: ${all.filter((l) => l.ingredientId).length} lines with an id, ${all.filter((l) => !l.ingredientId).length} null`);
    console.log(`Read back: ${orphans} ids that match no ingredient`);
    const problems = readBackProblems({ expected: entries.map((e) => e.id), known, verified, orphans });
    for (const problem of problems) console.error(`PROBLEM: ${problem}`);
    if (problems.length > 0) process.exitCode = 1;
  } else {
    console.log('Nothing was written.');
  }
} catch (error) {
  // The message can contain host names, so only the error name is printed.
  console.error(`FAILED: ${error instanceof Error ? error.name : 'unknown error'}`);
  process.exitCode = 3;
} finally {
  await client?.close();
}
