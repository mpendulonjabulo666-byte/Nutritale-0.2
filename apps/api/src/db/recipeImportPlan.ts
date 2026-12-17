/**
 * DB-4: turn the legacy recipes (JSON from tools/legacy_recipes.py) into the
 * documents for the `recipes` collection of the TEST database.
 *
 * Pure data: no database and no network. Every import is unverified. Allergens
 * that are missing or empty become null, which means unknown, never "safe".
 * Calories, macros and image links are dropped: they have no source on record.
 */
import { provenanceProblems, seedCatalogue } from '../../../../packages/catalogue-search/src/index.js';
import { canonicalAllergens, toCanonical } from '../../../../packages/markets/src/index.js';
import tagFile from './ingredientAllergens.json' with { type: 'json' };
import { lineMap } from './catalogueExpansionPlan.js';

export const RECIPE_LICENCE = 'NutriTale own, unreviewed';
const LEGACY_REPO = 'mpendulonjabulo666-byte.github.io';

export interface LegacyRecipe {
  id: string;
  file: string;
  title: string;
  description: string;
  meal_type: string;
  cuisine: string;
  difficulty: string;
  cook_time: number;
  servings: number;
  diet_tags?: string[];
  allergens?: string[];
  ingredients: { name: string; quantity: number; unit: string; display: string; category: string }[];
  steps: string[];
}

export interface ImportSource {
  /** Legacy repository commit the files were read from. */
  commit: string;
  /** Date they were read, YYYY-MM-DD. */
  date: string;
}

const norm = (text: string) => text.toLowerCase().split(/\s+/).filter(Boolean).join(' ');

/** Exact name or alias, or a listed line name (DB-5). Anything else stays null. */
const catalogueIds = new Map<string, string>(
  seedCatalogue.flatMap((entry) =>
    [...Object.values(entry.names), ...entry.aliases.map((a) => a.term)].map((term) => [norm(term), entry.id] as const),
  ),
);

export const ingredientIdFor = (name: string): string | null =>
  catalogueIds.get(norm(name)) ?? lineMap.get(norm(name)) ?? null;

/** The one allergen list: the UK/EU 14 (packages/markets). */
export const knownAllergens: readonly string[] = canonicalAllergens;

const ingredientTags: Record<string, { contains: string[]; complete: boolean }> = tagFile.tags;

/**
 * The legacy tags mapped to the canonical list, plus what the draft ingredient
 * tags add. Unreviewed, so it never goes into `allergens`.
 */
function allergenDraft(recipe: LegacyRecipe, lines: readonly { name: string; ingredientId: string | null }[]) {
  const legacy: unknown = recipe.allergens ?? [];
  if (!Array.isArray(legacy)) throw new Error(`${recipe.id}: allergens is not a list`);
  const found = new Set<string>(legacy.flatMap((word: string) => [...toCanonical(word)]));
  // The legacy word 'nuts' covered peanuts too, which are their own group.
  if (legacy.includes('nuts') && lines.some((l) => /peanut/i.test(l.name))) found.add('peanuts');
  const unknownFrom: string[] = [];
  for (const line of lines) {
    const tag = line.ingredientId ? ingredientTags[line.ingredientId] : undefined;
    tag?.contains.forEach((a) => found.add(a));
    if (!tag?.complete) unknownFrom.push(line.ingredientId ?? line.name);
  }
  return { allergensDraft: [...found].sort(), allergensDraftUnknownFrom: [...new Set(unknownFrom)].sort() };
}

/** Fail the healthy-only rules (tools/recipe_validator.py): kept, not counted toward 500. */
export const healthFlags: Readonly<Record<string, string>> = {
  'amagwinya-fat-cakes': 'deep-fried',
  'biltong-and-droewors-snack-board': 'processed-meat-centred',
  'boerewors-breakfast-rolls': 'processed-meat-centred',
  'bunny-chow-with-lamb-curry': 'takeaway-style dish',
  'greek-yogurt-parfait': 'added sugar above the limit',
  'koeksisters': 'deep-fried',
  'pap-wors-and-chakalaka-plate': 'processed-meat-centred',
  'vetkoek-with-curried-mince': 'deep-fried',
};

/** Hidden by the legacy app as unhealthy but passed by the script: the owner decides. */
export const healthReviews: Readonly<Record<string, string>> = {
  'malva-pudding': 'sugary dessert, hidden by the legacy app',
  'melktert-milk-tart': 'sugary dessert, hidden by the legacy app',
  'peppermint-crisp-tart': 'sugary dessert, hidden by the legacy app',
};

export function buildRecipeDocuments(recipes: readonly LegacyRecipe[], source: ImportSource) {
  const documents = recipes.map((r) => {
    const ingredients = r.ingredients.map((i, index) => ({ order: index + 1, ...i, ingredientId: ingredientIdFor(i.name) }));
    return {
    id: r.id,
    title: r.title,
    description: r.description,
    mealType: r.meal_type,
    cuisine: r.cuisine,
    difficulty: r.difficulty,
    cookTimeMinutes: r.cook_time,
    servings: r.servings,
    dietTags: r.diet_tags ?? [],
    ingredients,
    steps: r.steps,
    allergens: null,
    ...allergenDraft(r, ingredients),
    healthFlag: healthFlags[r.id] ?? null,
    healthReview: healthReviews[r.id] ?? null,
    // Internal record only; the app does not show it (CLAUDE.md, 17 Dec 2026).
    authorship: 'AI-written',
    sourceId: 'nutritale-own',
    sourceRef: `${LEGACY_REPO}@${source.commit}:nutritale/data/${r.file}#${r.id}`,
    licence: RECIPE_LICENCE,
    attribution: '',
    retrievedAt: source.date,
    trustRank: 1 as const,
    verified: false,
    verifiedBy: null,
    verifiedAt: null,
    market: '*' as const,
    updatedAt: source.date,
    };
  });

  const ids = new Set(documents.map((d) => d.id));
  if (ids.size !== documents.length) throw new Error('duplicate recipe ids');
  const bad = documents
    .map((d) => ({ id: d.id, problems: provenanceProblems(d) }))
    .filter((d) => d.problems.length > 0);
  if (bad.length > 0) throw new Error(`recipes fail the provenance check: ${JSON.stringify(bad)}`);
  return documents;
}

const text = { bsonType: 'string', minLength: 1 };

export const recipeValidator = {
  $jsonSchema: {
    bsonType: 'object',
    required: [
      'id', 'title', 'ingredients', 'steps', 'allergens', 'authorship', 'sourceId', 'sourceRef', 'licence',
      'attribution', 'retrievedAt', 'trustRank', 'verified', 'verifiedBy', 'verifiedAt', 'market', 'updatedAt',
    ],
    properties: {
      id: text,
      title: text,
      authorship: text,
      sourceId: text,
      sourceRef: text,
      licence: text,
      ingredients: { bsonType: 'array', minItems: 1 },
      steps: { bsonType: 'array', minItems: 1 },
      allergens: { bsonType: ['array', 'null'], items: { enum: knownAllergens } },
      attribution: { bsonType: 'string' },
      trustRank: { bsonType: 'int', minimum: 1, maximum: 5 },
      verified: { bsonType: 'bool' },
      verifiedBy: { bsonType: ['string', 'null'] },
      verifiedAt: { bsonType: ['string', 'null'] },
      market: { enum: ['ZA', 'GB', 'US', '*'] },
    },
  },
};
