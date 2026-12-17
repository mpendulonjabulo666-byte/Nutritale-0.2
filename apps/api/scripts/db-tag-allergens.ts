/**
 * Store the DRAFT allergen tags on the TEST catalogue. Dry run by default.
 * Fields: allergenTags {contains, complete} and allergenTagsVerified: false.
 * complete: false means unknown, never safe. No market is switched on.
 * MONGODB_DB must be exactly 'nutritale_test'. Nothing else is changed.
 */
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import file from '../src/db/ingredientAllergens.json' with { type: 'json' };
import { assertTestDatabase } from '../src/db/testSetupPlan.js';

const write = process.argv.includes('--write');
const tags: Record<string, { contains: string[]; complete: boolean }> = file.tags;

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
  const ingredients = client.db(dbName).collection('ingredients');
  const stored = (await ingredients.distinct('id')) as string[];
  const untagged = stored.filter((id) => !tags[id]);
  const absent = Object.keys(tags).filter((id) => !stored.includes(id));
  console.log(`MODE: ${write ? 'WRITE' : 'DRY RUN'} on ${dbName}: ${stored.length} stored, ${untagged.length} without a tag, ${absent.length} tags without an ingredient`);
  if (untagged.length > 0 || absent.length > 0) {
    console.error('Checks failed. Nothing was written.');
    process.exitCode = 1;
  } else if (write) {
    await ingredients.bulkWrite(stored.map((id) => ({
      updateOne: { filter: { id }, update: { $set: { allergenTags: tags[id], allergenTagsVerified: false } } },
    })));
    console.log(`Read back: ${await ingredients.countDocuments({ allergenTags: { $exists: true } })} tagged, ` +
      `${await ingredients.countDocuments({ 'allergenTags.complete': false })} unknown or partial, ` +
      `${await ingredients.countDocuments({ allergenTagsVerified: true })} marked verified`);
  } else {
    console.log('Nothing was written.');
  }
} catch (error) {
  console.error(`FAILED: ${error instanceof Error ? error.name : 'unknown error'}`);
  process.exitCode = 3;
} finally {
  await client?.close();
}
