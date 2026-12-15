import { describe, expect, it } from 'vitest';
import { assertTestDatabase, buildWritePlan, describePlan, TEST_DB } from '../db/testSetupPlan.js';
import { provenanceProblems } from '../../../../packages/catalogue-search/src/index.js';

describe('DB-3 test database write plan', () => {
  const plan = buildWritePlan();

  it('targets only the test database', () => {
    expect(plan.database).toBe('nutritale_test');
    expect(assertTestDatabase(TEST_DB)).toBe('nutritale_test');
  });

  it.each(['nutritale', '', 'NUTRITALE_TEST', 'nutritale_test ', undefined])(
    'refuses database name %j',
    (name) => {
      expect(() => assertTestDatabase(name)).toThrow(/refusing to run/);
    },
  );

  it('has 4 collections, each with one unique index', () => {
    expect(plan.collections.map((c) => c.name)).toEqual(['data_sources', 'ingredients', 'equipment', 'assets']);
    expect(plan.collections.map((c) => c.uniqueIndex)).toEqual(['id', 'id', 'id', 'sha256']);
  });

  it('writes 46 documents: 1 source and 45 ingredients, nothing in equipment or assets', () => {
    const counts = Object.fromEntries(plan.collections.map((c) => [c.name, c.documents.length]));
    expect(counts).toEqual({ data_sources: 1, ingredients: 45, equipment: 0, assets: 0 });
  });

  it('every ingredient document passes the provenance check and is unverified', () => {
    const ingredients = plan.collections.find((c) => c.name === 'ingredients')!.documents;
    for (const doc of ingredients) {
      expect(provenanceProblems(doc)).toEqual([]);
      expect(doc.verified).toBe(false);
    }
  });

  it('the ingredient validator requires every provenance field', () => {
    const required = plan.collections.find((c) => c.name === 'ingredients')!.validator.$jsonSchema.required;
    for (const field of ['sourceId', 'licence', 'trustRank', 'verified', 'market', 'retrievedAt']) {
      expect(required).toContain(field);
    }
  });

  it('the dry-run description contains no connection string', () => {
    const text = describePlan(plan).join('\n');
    expect(text).toContain('Totals: 4 collections, 4 unique indexes, 46 documents.');
    expect(text).not.toMatch(/mongodb(\+srv)?:\/\//);
  });
});
