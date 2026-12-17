/**
 * DB-5: add the proposed ingredients to the Atlas TEST catalogue and set the
 * ingredient ids on recipe lines. Dry run by default (reads Atlas, writes nothing).
 *
 *   npx tsx apps/api/scripts/db-expand-catalogue.ts            # dry run
 *   npx tsx apps/api/scripts/db-expand-catalogue.ts --write    # owner's yes needed first
 *
 * MONGODB_DB must be exactly 'nutritale_test'. The connection string is never
 * printed. It only inserts missing ingredients and fills ids that are null, so
 * re-running changes nothing. Undo: restore the backup taken before the write.
 */
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { isDeepStrictEqual } from 'node:util';
import { buildCatalogueDocuments } from '../src/db/catalogueExpansionPlan.js';
import { ingredientIdFor } from '../src/db/recipeImportPlan.js';
import { assertTestDatabase } from '../src/db/testSetupPlan.js';

interface Line {
  name: string;
  ingredientId: string | null;
}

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

  const have = new Set((await ingredients.distinct('id')) as string[]);
  const missing = entries.filter((e) => !have.has(e.id));
  const stored = await recipes.find().toArray();
  let lines = 0;
  const updates = stored.flatMap((recipe) => {
    const before = recipe.ingredients as Line[];
    const after = before.map((line) => {
      const id = line.ingredientId ?? ingredientIdFor(line.name);
      if (id !== line.ingredientId) lines += 1;
      return { ...line, ingredientId: id };
    });
    return isDeepStrictEqual(before, after) ? [] : [{ _id: recipe._id, after }];
  });

  console.log(`MODE: ${write ? 'WRITE' : 'DRY RUN'} on ${dbName}`);
  console.log(`Ingredients: ${have.size} stored, ${missing.length} to insert`);
  console.log(`Recipes: ${stored.length} stored, ${updates.length} to update, ${lines} lines to get an id`);

  if (write) {
    if (missing.length > 0) await ingredients.insertMany(missing);
    for (const u of updates) await recipes.updateOne({ _id: u._id }, { $set: { ingredients: u.after } });
    const known = new Set((await ingredients.distinct('id')) as string[]);
    const all = (await recipes.find().toArray()).flatMap((r) => r.ingredients as Line[]);
    console.log(`Read back: ${await ingredients.countDocuments()} ingredients, ${await ingredients.countDocuments({ verified: true })} verified true`);
    console.log(`Read back: ${await recipes.countDocuments()} recipes, ${all.length} lines`);
    console.log(`Read back: ${all.filter((l) => l.ingredientId).length} lines with an id, ${all.filter((l) => !l.ingredientId).length} null`);
    console.log(`Read back: ${all.filter((l) => l.ingredientId && !known.has(l.ingredientId)).length} ids that match no ingredient`);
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
