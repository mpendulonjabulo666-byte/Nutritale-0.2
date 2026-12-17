/**
 * DB-4: turn the legacy recipes (JSON from tools/legacy_recipes.py) into the
 * documents for the `recipes` collection of the TEST database.
 *
 * Pure data: no database and no network. Every import is unverified. Allergens
 * that are missing or empty become null, which means unknown, never "safe".
 * Calories, macros and image links are dropped: they have no source on record.
 */
import { provenanceProblems, seedCatalogue } from '../../../../packages/catalogue-search/src/index.js';
import { markets } from '../../../../packages/markets/src/index.js';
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

/**
 * Every tag a recipe may carry: the market allergen ids plus the words the
 * legacy scanner used. The two sets differ ('dairy' and 'milk'), so a filter
 * must never read a missing tag as safe. No tag is converted here.
 */
export const knownAllergens: readonly string[] = [
  ...new Set<string>([
    ...markets.flatMap((m) => m.allergenRule.allergens),
    'dairy', 'eggs', 'fish', 'gluten', 'nuts', 'sesame', 'soy',
  ]),
];

/** Missing or empty becomes null (unknown). Anything not on the list is refused. */
function allergenTags(recipe: LegacyRecipe): string[] | null {
  const tags: unknown = recipe.allergens;
  if (tags === undefined || tags === null) return null;
  if (!Array.isArray(tags)) throw new Error(`${recipe.id}: allergens is not a list`);
  const unknown = tags.filter((t) => !knownAllergens.includes(t));
  if (unknown.length > 0) throw new Error(`${recipe.id}: unknown allergen ${unknown.join(', ')}`);
  return tags.length > 0 ? (tags as string[]) : null;
}

export function buildRecipeDocuments(recipes: readonly LegacyRecipe[], source: ImportSource) {
  const documents = recipes.map((r) => ({
    id: r.id,
    title: r.title,
    description: r.description,
    mealType: r.meal_type,
    cuisine: r.cuisine,
    difficulty: r.difficulty,
    cookTimeMinutes: r.cook_time,
    servings: r.servings,
    dietTags: r.diet_tags ?? [],
    ingredients: r.ingredients.map((i, index) => ({
      order: index + 1,
      ...i,
      ingredientId: ingredientIdFor(i.name),
    })),
    steps: r.steps,
    allergens: allergenTags(r),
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
  }));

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
