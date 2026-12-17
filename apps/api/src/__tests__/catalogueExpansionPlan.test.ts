import { describe, expect, it } from 'vitest';
import { buildCatalogueDocuments, lineMap } from '../db/catalogueExpansionPlan.js';
import { seedCatalogue } from '../../../../packages/catalogue-search/src/index.js';

describe('DB-5 catalogue expansion', () => {
  const docs = buildCatalogueDocuments();

  it('has 156 entries, all unverified and without substitutes', () => {
    expect(docs).toHaveLength(156);
    expect(docs.filter((d) => d.verified || d.substitutes.length > 0)).toEqual([]);
  });

  it('gives no name or alias to two different ingredients', () => {
    const owners = new Map<string, Set<string>>();
    for (const e of [...seedCatalogue, ...docs]) {
      for (const term of [...Object.values(e.names), ...e.aliases.map((a) => a.term)]) {
        const key = String(term).toLowerCase();
        owners.set(key, (owners.get(key) ?? new Set()).add(e.id));
      }
    }
    expect([...owners].filter(([, ids]) => ids.size > 1)).toEqual([]);
  });

  it.each(['baby spinach', 'baby spinach, chopped'])('maps %j to its own entry', (name) => {
    expect(lineMap.get(name)).toBe('baby-spinach');
  });

  it.each(['salt and pepper', 'kale or spinach', 'penne or spaghetti'])('leaves %j for review', (name) => {
    expect(lineMap.has(name)).toBe(false);
  });
});
