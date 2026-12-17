/**
 * DB-3 first write plan for the Atlas TEST database (docs/DATABASE_PLAN.md).
 *
 * Pure data: building the plan needs no database and no network, so the dry
 * run and the tests use exactly what --write would send. Only the database
 * named in TEST_DB is ever a target; the real `nutritale` database is refused.
 */
import {
  dataSources,
  provenanceProblems,
  seedCatalogue,
} from '../../../../packages/catalogue-search/src/index.js';

export const TEST_DB = 'nutritale_test';

const PROVENANCE_REQUIRED = [
  'sourceId',
  'sourceRef',
  'licence',
  'attribution',
  'retrievedAt',
  'trustRank',
  'verified',
  'verifiedBy',
  'verifiedAt',
  'market',
  'updatedAt',
] as const;

const provenanceProperties = {
  sourceId: { bsonType: 'string', minLength: 1 },
  sourceRef: { bsonType: 'string', minLength: 1 },
  licence: { bsonType: 'string', minLength: 1 },
  attribution: { bsonType: 'string' },
  retrievedAt: { bsonType: 'string', pattern: '^\\d{4}-\\d{2}-\\d{2}$' },
  trustRank: { bsonType: 'int', minimum: 1, maximum: 5 },
  verified: { bsonType: 'bool' },
  verifiedBy: { bsonType: ['string', 'null'] },
  verifiedAt: { bsonType: ['string', 'null'] },
  market: { enum: ['ZA', 'GB', 'US', '*'] },
  updatedAt: { bsonType: 'string', pattern: '^\\d{4}-\\d{2}-\\d{2}$' },
};

export interface CollectionPlan {
  name: string;
  validator: { $jsonSchema: Record<string, unknown> };
  uniqueIndex: string;
  documents: Record<string, unknown>[];
}

export interface WritePlan {
  database: string;
  collections: CollectionPlan[];
}

/** Throws if the database name is anything but the test database. */
export function assertTestDatabase(name: string | undefined): string {
  if (name !== TEST_DB) {
    throw new Error(`refusing to run: database must be '${TEST_DB}', got '${name ?? '(not set)'}'`);
  }
  return name;
}

export function buildWritePlan(): WritePlan {
  const bad = seedCatalogue
    .map((r) => ({ id: r.id, problems: provenanceProblems(r) }))
    .filter((r) => r.problems.length > 0);
  if (bad.length > 0) {
    throw new Error(`seed records fail the provenance check: ${JSON.stringify(bad)}`);
  }

  return {
    database: TEST_DB,
    collections: [
      {
        name: 'data_sources',
        validator: {
          $jsonSchema: {
            bsonType: 'object',
            required: ['id', 'name', 'licence', 'cachingRule', 'attribution', 'trustRank', 'status'],
            properties: {
              id: { bsonType: 'string', minLength: 1 },
              name: { bsonType: 'string', minLength: 1 },
              licence: { bsonType: 'string', minLength: 1 },
              termsUrl: { bsonType: ['string', 'null'] },
              termsReadAt: { bsonType: ['string', 'null'] },
              cachingRule: { bsonType: 'string' },
              attribution: { bsonType: 'string' },
              trustRank: { bsonType: 'int', minimum: 1, maximum: 5 },
              status: { enum: ['active', 'planned', 'waiting', 'excluded'] },
            },
          },
        },
        uniqueIndex: 'id',
        documents: dataSources.map((s) => ({ ...s })),
      },
      {
        name: 'ingredients',
        validator: {
          $jsonSchema: {
            bsonType: 'object',
            required: ['id', 'names', 'category', 'aliases', 'substitutes', ...PROVENANCE_REQUIRED],
            properties: {
              id: { bsonType: 'string', minLength: 1 },
              names: { bsonType: 'object', required: ['*'] },
              category: { bsonType: 'string', minLength: 1 },
              aliases: { bsonType: 'array' },
              substitutes: { bsonType: 'array' },
              ...provenanceProperties,
            },
          },
        },
        uniqueIndex: 'id',
        documents: seedCatalogue.map((r) => ({ ...r })),
      },
      {
        name: 'equipment',
        validator: {
          $jsonSchema: {
            bsonType: 'object',
            required: ['id', 'names', 'category', ...PROVENANCE_REQUIRED],
            properties: {
              id: { bsonType: 'string', minLength: 1 },
              names: { bsonType: 'object', required: ['*'] },
              category: { bsonType: 'string', minLength: 1 },
              assetId: { bsonType: ['string', 'null'] },
              ...provenanceProperties,
            },
          },
        },
        uniqueIndex: 'id',
        documents: [], // waits for the owner's equipment list
      },
      {
        name: 'assets',
        validator: {
          $jsonSchema: {
            bsonType: 'object',
            required: ['id', 'sha256', 'licence', 'source', 'owner', 'credit'],
            properties: {
              id: { bsonType: 'string', minLength: 1 },
              sha256: { bsonType: 'string', pattern: '^[0-9a-f]{64}$' },
              licence: { bsonType: 'string', minLength: 1 },
              source: { bsonType: 'string', minLength: 1 },
              owner: { bsonType: 'string', minLength: 1 },
              credit: { bsonType: 'string' },
              permissionNote: { bsonType: ['string', 'null'] },
            },
          },
        },
        uniqueIndex: 'sha256',
        documents: [], // waits for the owner's photos and licences
      },
    ],
  };
}

/** Short, secret-free description of the plan for the dry run. */
export function describePlan(plan: WritePlan): string[] {
  const lines = [`Target database: ${plan.database} (the real 'nutritale' database is never touched)`];
  let total = 0;
  for (const c of plan.collections) {
    const required = (c.validator.$jsonSchema.required as string[]).length;
    lines.push(
      `- create collection '${c.name}' with a JSON schema validator (${required} required fields), ` +
        `unique index on '${c.uniqueIndex}', upsert ${c.documents.length} documents`,
    );
    total += c.documents.length;
  }
  lines.push(`Totals: ${plan.collections.length} collections, ${plan.collections.length} unique indexes, ${total} documents.`);
  return lines;
}
