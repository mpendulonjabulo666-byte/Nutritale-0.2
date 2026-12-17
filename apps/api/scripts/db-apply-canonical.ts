/**
 * Bring the TEST database up to the canonical allergen list (17 Dec 2026).
 * Dry run by default.
 *
 *   npx tsx apps/api/scripts/db-apply-canonical.ts <legacy.json> <commit> <date> [--write]
 *
 * It inserts ingredients added by tools/catalogue_step.py, re-sets the draft
 * tags, and sets allergens: null, the draft list and the health flags on the
 * imported legacy recipes. It deletes nothing. It does not touch collection
 * settings: Atlas refuses collMod for this user (code 8000), so the rules are
 * enforced by the code that writes.
 */
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { buildAdditionDocuments } from '../src/db/catalogueExpansionPlan.js';
import file from '../src/db/ingredientAllergens.json' with { type: 'json' };
import { buildRecipeDocuments } from '../src/db/recipeImportPlan.js';
import { assertTestDatabase } from '../src/db/testSetupPlan.js';

const write = process.argv.includes('--write');
const [input, commit, date] = process.argv.slice(2).filter((a) => !a.startsWith('--'));
if (!input || !commit || !date) {
  console.error('usage: db-apply-canonical.ts <legacy.json> <commit> <date> [--write]');
  process.exit(2);
}
const tags: Record<string, { contains: string[]; complete: boolean }> = file.tags;
const legacy = JSON.parse(readFileSync(input, 'utf8')) as Parameters<typeof buildRecipeDocuments>[0];
const documents = buildRecipeDocuments(legacy, { commit, date });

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
  const stored = new Set((await ingredients.distinct('id')) as string[]);
  const additions = buildAdditionDocuments().filter((a) => !stored.has(a.id));
  const all = [...stored, ...additions.map((a) => a.id)];
  const untagged = all.filter((id) => !tags[id]);
  const recipeIds = new Set((await recipes.distinct('id')) as string[]);
  const missing = documents.filter((d) => !recipeIds.has(d.id));
  console.log(`MODE: ${write ? 'WRITE' : 'DRY RUN'} on ${dbName}: ${additions.length} ingredients to add, ` +
    `${all.length} to tag (${untagged.length} without a tag), ${documents.length} legacy recipes to update ` +
    `(${missing.length} not stored), ${documents.filter((d) => d.healthFlag).length} health flags, ` +
    `${documents.filter((d) => d.healthReview).length} for review`);
  if (untagged.length > 0 || missing.length > 0) {
    console.error('Checks failed. Nothing was written.');
    process.exitCode = 1;
  } else if (write) {
    if (additions.length > 0) await ingredients.insertMany(additions);
    await ingredients.bulkWrite(all.map((id) => ({
      updateOne: { filter: { id }, update: { $set: { allergenTags: tags[id], allergenTagsVerified: false } } },
    })));
    await recipes.bulkWrite(documents.map((d) => ({
      updateOne: { filter: { id: d.id }, update: { $set: {
        allergens: d.allergens, allergensDraft: d.allergensDraft, allergensDraftUnknownFrom: d.allergensDraftUnknownFrom,
        healthFlag: d.healthFlag, healthReview: d.healthReview,
      } } },
    })));
    console.log(`Read back: ${await ingredients.countDocuments()} ingredients, ${await recipes.countDocuments()} recipes, ` +
      `${await recipes.countDocuments({ allergens: null })} with allergens null, ` +
      `${await recipes.countDocuments({ healthFlag: { $type: 'string' } })} health-flagged, ` +
      `${await recipes.countDocuments({ healthReview: { $type: 'string' } })} for review, ` +
      `${await ingredients.countDocuments({ 'allergenTags.contains': 'wheat' })} tags still using 'wheat', ` +
      `${await recipes.countDocuments({ verified: true })} recipes verified true`);
  } else {
    console.log('Nothing was written.');
  }
} catch (error) {
  console.error(`FAILED: ${error instanceof Error ? error.name : 'unknown error'} code=${(error as { code?: number }).code ?? 'none'}`);
  process.exitCode = 3;
} finally {
  await client?.close();
}
