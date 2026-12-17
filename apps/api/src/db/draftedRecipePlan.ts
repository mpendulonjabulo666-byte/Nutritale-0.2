/**
 * Job 5: turn recipes that passed tools/recipe_validator.py into documents for
 * the TEST database. Pure: no database. Everything stays unverified.
 */
import { provenanceProblems } from '../../../../packages/catalogue-search/src/index.js';
import { knownAllergens, RECIPE_LICENCE } from './recipeImportPlan.js';

export interface CheckedRecipe {
  id: string;
  title: string;
  description: string;
  mealType: string;
  cuisine: string;
  difficulty: string;
  cookTimeMinutes: number;
  servings: number;
  dietTags: string[];
  equipment: string[];
  ingredients: { ingredientId: string; name: string; quantity: number | null; unit: string; original: string }[];
  steps: string[];
  allergens: null;
  allergensDraft: string[];
  allergensDraftUnknownFrom: string[];
  status: string;
}

export function buildDraftedDocuments(
  recipes: readonly CheckedRecipe[],
  categories: ReadonlyMap<string, string>,
  batch: string,
  date: string,
) {
  const documents = recipes.map(({ status, ingredients, ...r }) => {
    if (status !== 'script-checked') throw new Error(`${r.id}: not script-checked`);
    if ('verified' in r) throw new Error(`${r.id}: a draft may not carry 'verified'`);
    if (r.allergens !== null) throw new Error(`${r.id}: allergens stays null until a person reviews`);
    if (!Array.isArray(r.allergensDraft) || r.allergensDraft.some((a) => !knownAllergens.includes(a))) {
      throw new Error(`${r.id}: allergensDraft must use the canonical list`);
    }
    return {
      ...r,
      ingredients: ingredients.map((i, index) => {
        const category = categories.get(i.ingredientId);
        if (!category) throw new Error(`${r.id}: no ingredient ${i.ingredientId}`);
        const { original, ...line } = i;
        return { order: index + 1, ...line, display: original, category };
      }),
      status,
      healthFlag: null,
      healthReview: null,
      authorship: 'AI-written',
      sourceId: 'nutritale-own',
      sourceRef: `drafted ${batch}#${r.id}`,
      licence: RECIPE_LICENCE,
      attribution: '',
      retrievedAt: date,
      trustRank: 1 as const,
      verified: false,
      verifiedBy: null,
      verifiedAt: null,
      market: '*' as const,
      updatedAt: date,
    };
  });
  if (new Set(documents.map((d) => d.id)).size !== documents.length) throw new Error('duplicate recipe ids');
  const bad = documents.filter((d) => provenanceProblems(d).length > 0);
  if (bad.length > 0) throw new Error(`recipes fail the provenance check: ${bad.map((d) => d.id).join(', ')}`);
  return documents;
}
