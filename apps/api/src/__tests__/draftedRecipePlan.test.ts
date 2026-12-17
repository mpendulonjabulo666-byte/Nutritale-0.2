import { describe, expect, it } from 'vitest';
import { buildDraftedDocuments, type CheckedRecipe } from '../db/draftedRecipePlan.js';

const recipe: CheckedRecipe = {
  id: 'test-bowl', title: 'Test bowl', description: 'For tests only.', mealType: 'lunch', cuisine: 'x', difficulty: 'easy',
  cookTimeMinutes: 5, servings: 1, dietTags: [], equipment: [], steps: ['Mix it.', 'Serve it.'],
  ingredients: [{ ingredientId: 'onion', name: 'Onion', quantity: 1, unit: 'piece', original: '1 Onion' }],
  allergens: null, allergensDraft: [], allergensDraftUnknownFrom: ['onion'], status: 'script-checked',
};
const build = (extra: object = {}) =>
  buildDraftedDocuments([{ ...recipe, ...extra }], new Map([['onion', 'Produce']]), 'batch-1', '2026-12-17');

describe('drafted recipe documents', () => {
  it('are unverified, AI-written and keep unknown allergens as null', () => {
    const [doc] = build();
    expect(doc).toMatchObject({ verified: false, authorship: 'AI-written', allergens: null, status: 'script-checked' });
    expect(doc!.ingredients[0]).toMatchObject({ order: 1, display: '1 Onion', category: 'Produce' });
  });

  it.each([
    ['not checked', { status: 'draft' }],
    ['carries verified', { verified: true }],
    ['carries reviewed-looking allergens', { allergens: ['milk'] }],
    ['unknown allergen', { allergensDraft: ['dust'] }],
  ])('refuses a recipe that is %s', (_name, extra) => {
    expect(() => build(extra)).toThrow();
  });

  it('refuses an ingredient that is not in the catalogue', () => {
    expect(() => buildDraftedDocuments([recipe], new Map(), 'b', '2026-12-17')).toThrow(/no ingredient/);
  });
});
