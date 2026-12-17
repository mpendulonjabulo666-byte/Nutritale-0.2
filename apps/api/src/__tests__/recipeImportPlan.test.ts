import { describe, expect, it } from 'vitest';
import { buildRecipeDocuments, type LegacyRecipe, RECIPE_LICENCE } from '../db/recipeImportPlan.js';

// Made-up recipe: no legacy data is copied into the repo.
const recipe: LegacyRecipe = {
  id: 'test-soup',
  file: 'seed_recipes.php',
  title: 'Test soup',
  description: 'For tests.',
  meal_type: 'dinner',
  cuisine: 'International',
  difficulty: 'easy',
  cook_time: 10,
  servings: 2,
  ingredients: [
    { name: 'Dhania', quantity: 1, unit: 'bunch', display: '1 bunch', category: 'produce' },
    { name: 'Moon dust', quantity: 1, unit: 'g', display: '1 g', category: 'pantry' },
  ],
  steps: ['Cook.'],
};
const source = { commit: 'abc1234', date: '2026-12-17' };
const build = (extra: object = {}) => buildRecipeDocuments([{ ...recipe, ...extra }], source)[0]!;

describe('DB-4 recipe import plan', () => {
  it('marks every import unverified, with provenance', () => {
    const doc = build();
    expect(doc).toMatchObject({ verified: false, verifiedBy: null, verifiedAt: null, licence: RECIPE_LICENCE });
    expect(doc.sourceRef).toBe('mpendulonjabulo666-byte.github.io@abc1234:nutritale/data/seed_recipes.php#test-soup');
  });

  it('leaves allergens null and keeps the mapped list as a draft', () => {
    const doc = build({ allergens: ['dairy', 'sesame'] });
    expect(doc.allergens).toBeNull();
    expect(doc.allergensDraft).toEqual(['milk', 'sesame']);
    expect(doc.allergensDraftUnknownFrom).toContain('Moon dust');
  });

  it('adds peanuts when a legacy "nuts" tag sits on a peanut recipe', () => {
    const ingredients = [{ ...recipe.ingredients[0]!, name: 'Raw peanuts' }];
    expect(build({ ingredients, allergens: ['nuts'] }).allergensDraft).toEqual(['peanuts', 'tree-nuts']);
  });

  it('flags a recipe that fails healthy-only', () => {
    expect(build({ id: 'koeksisters' }).healthFlag).toBe('deep-fried');
    expect(build().healthFlag).toBeNull();
  });

  it('gives an ingredient id only on an exact name or alias', () => {
    expect(build().ingredients.map((i) => i.ingredientId)).toEqual(['coriander', null]);
  });

  it('uses the DB-5 line map for listed line names', () => {
    const ingredients = [{ ...recipe.ingredients[0]!, name: 'Onion, chopped' }];
    expect(build({ ingredients }).ingredients[0]!.ingredientId).toBe('onion');
  });

  it('drops nutrition numbers and image links', () => {
    const doc = build({ calories: 340, protein: 12, image_url: 'https://example.com/a.jpg' });
    expect(Object.keys(doc)).not.toEqual(expect.arrayContaining(['calories']));
    expect(JSON.stringify(doc)).not.toMatch(/calories|protein|example\.com/);
  });

  it('refuses duplicate ids', () => {
    expect(() => buildRecipeDocuments([recipe, recipe], source)).toThrow(/duplicate/);
  });

  it('refuses a bad date', () => {
    expect(() => buildRecipeDocuments([recipe], { ...source, date: 'today' })).toThrow(/provenance/);
  });
});
