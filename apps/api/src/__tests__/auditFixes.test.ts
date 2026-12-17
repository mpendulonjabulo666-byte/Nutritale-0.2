import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { missingCollections, planLineUpdates, readBackProblems } from '../db/catalogueUpdate.js';
import { buildRecipeDocuments, knownAllergens, type LegacyRecipe } from '../db/recipeImportPlan.js';

const recipe: LegacyRecipe = {
  id: 'test', file: 'seed_recipes.php', title: 'T', description: '', meal_type: 'dinner', cuisine: 'x',
  difficulty: 'easy', cook_time: 1, servings: 1, steps: ['Cook.'],
  ingredients: [{ name: 'Salt', quantity: 1, unit: 'g', display: '1 g', category: 'pantry' }],
};
const build = (allergens: unknown) =>
  buildRecipeDocuments([{ ...recipe, allergens } as LegacyRecipe], { commit: 'abc', date: '2026-12-17' });

describe('allergen values', () => {
  it.each([['Dairy'], ['none'], ['milk', 'mlik']])('refuses unknown tags %j', (...tags) => {
    expect(() => build(tags)).toThrow(/unknown allergen/);
  });

  it('refuses a string instead of a list', () => {
    expect(() => build('milk')).toThrow(/not a list/);
  });

  it('knows both the market ids and the legacy words', () => {
    expect(knownAllergens).toEqual(expect.arrayContaining(['milk', 'dairy', 'tree-nuts', 'nuts']));
  });
});

describe('catalogue update checks', () => {
  const line = (name: string, ingredientId: string | null) => ({ name, ingredientId });

  it('reports a missing collection', () => {
    expect(missingCollections(['ingredients'], ['ingredients', 'recipes'])).toEqual(['recipes']);
  });

  it('fills and changes ids on unverified recipes only, and never removes one', () => {
    const ingredients = [line('Baby spinach', 'spinach'), line('Onion, chopped', null), line('Moon dust', 'kept')];
    const plan = planLineUpdates([{ verified: false, ingredients }, { verified: true, ingredients }]);
    expect(plan.updates).toHaveLength(1);
    expect([plan.filled, plan.changed]).toEqual([1, 1]);
    expect(plan.updates[0]!.after.map((l) => l.ingredientId)).toEqual(['baby-spinach', 'onion', 'kept']);
  });

  it('reports every bad read-back, and nothing for a good one', () => {
    const good = { expected: ['a'], known: new Set(['a']), verified: 0, orphans: 0 };
    expect(readBackProblems(good)).toEqual([]);
    expect(readBackProblems({ expected: ['a', 'b'], known: new Set(['a']), verified: 1, orphans: 2 })).toHaveLength(3);
  });
});

describe('import script flags', () => {
  const api = fileURLToPath(new URL('../..', import.meta.url));
  it('refuses --write together with --compare', () => {
    const run = spawnSync(process.execPath, ['--import', 'tsx', 'scripts/db-import-recipes.ts', 'x.json', 'abc', '2026-12-17', '--write', '--compare'], { cwd: api, encoding: 'utf8' });
    expect(run.status).toBe(2);
    expect(run.stderr).toMatch(/not both/);
  });
});
