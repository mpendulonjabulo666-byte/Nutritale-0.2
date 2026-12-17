import { describe, expect, it } from 'vitest';
import file from '../db/ingredientAllergens.json' with { type: 'json' };
import { buildAdditionDocuments, buildCatalogueDocuments } from '../db/catalogueExpansionPlan.js';
import { knownAllergens } from '../db/recipeImportPlan.js';
import { seedCatalogue } from '../../../../packages/catalogue-search/src/index.js';

const tags: Record<string, { contains: string[]; complete: boolean }> = file.tags;
const ids = [...seedCatalogue, ...buildCatalogueDocuments(), ...buildAdditionDocuments()].map((e) => e.id);

describe('draft allergen tags', () => {
  it('covers every catalogue ingredient and nothing else', () => {
    expect(Object.keys(tags).sort()).toEqual([...ids].sort());
  });

  it('uses only known allergen words', () => {
    expect(Object.values(tags).flatMap((t) => t.contains).filter((a) => !knownAllergens.includes(a))).toEqual([]);
  });

  it('is unverified, with a quoted official source for every rule', () => {
    expect(file.verified).toBe(false);
    for (const rule of file.rules) {
      expect(rule.verified).toBe(false);
      expect(rule.citation.url).toMatch(/^https:\/\/www\.(gov\.uk|fda\.gov)\//);
      expect(rule.citation.quote.length).toBeGreaterThan(2);
    }
    const cited = new Set(file.rules.map((r) => r.allergen));
    expect(Object.values(tags).flatMap((t) => t.contains).filter((a) => !cited.has(a))).toEqual([]);
  });

  it.each(['vegetable-oil', 'curry-powder', 'beef-stock', 'chutney', 'biltong', 'raisins'])('leaves %s unknown', (id) => {
    expect(tags[id]!.complete).toBe(false);
  });

  it.each([['milk', 'milk'], ['tahini', 'sesame'], ['soy-sauce', 'soybeans'], ['plain-flour', 'gluten-cereals']])('tags %s with %s', (id, allergen) => {
    expect(tags[id]!.contains).toContain(allergen);
  });
});
