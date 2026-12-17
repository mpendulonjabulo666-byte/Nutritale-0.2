/**
 * Mock data for building screens before the API exists (job J06).
 * Recipe names, counts and times come from design/prototype/ (which took them from the legacy
 * NutriTale seed file). They are NOT verified. No photos: the legacy photos have no licence on record.
 */

export type DietTag = 'Vegetarian' | 'Vegan';

export interface MockRecipe {
  id: string;
  title: string;
  /** Shown on the card badge; undefined when the prototype gives no time. */
  time?: string;
  have: number;
  total: number;
  diet: DietTag;
}

export const recipes: MockRecipe[] = [
  { id: 'overnight-oats', title: 'Overnight Oats with Mixed Berries', time: '10 min + overnight', have: 3, total: 5, diet: 'Vegetarian' },
  { id: 'chickpea-stir-fry', title: 'Chickpea & Vegetable Stir-Fry', time: '20 min', have: 4, total: 6, diet: 'Vegan' },
  { id: 'chakalaka-bean-stew', title: 'Chakalaka and Bean Stew', have: 6, total: 8, diet: 'Vegan' },
];

export interface MockPantryItem {
  id: string;
  name: string;
  category: string;
  /** Empty = counted by piece. "g" and "L" print without a space; anything else is pluralised. */
  unit: string;
  qty: number;
  /** Amount one tap on plus or minus changes. */
  step: number;
  /** Days until expiry; undefined = no date. */
  expiresInDays?: number;
}

/**
 * 12 items, two of them to use soon (prototype Home: "12 items · 2 to use soon").
 * Names, categories, units and days come from design/prototype/Pantry.dc.html. NOT verified data.
 */
export const pantry: MockPantryItem[] = [
  { id: 'spinach', name: 'Spinach', category: 'Produce', unit: 'bunch', qty: 1, step: 1, expiresInDays: 3 },
  { id: 'onion', name: 'Onions', category: 'Produce', unit: '', qty: 4, step: 1, expiresInDays: 14 },
  { id: 'carrot', name: 'Carrots', category: 'Produce', unit: '', qty: 6, step: 1, expiresInDays: 10 },
  { id: 'pepper', name: 'Red pepper', category: 'Produce', unit: '', qty: 1, step: 1, expiresInDays: 6 },
  { id: 'milk', name: 'Milk', category: 'Dairy and eggs', unit: 'L', qty: 1, step: 1, expiresInDays: 2 },
  { id: 'eggs', name: 'Eggs', category: 'Dairy and eggs', unit: '', qty: 6, step: 1, expiresInDays: 12 },
  { id: 'oats', name: 'Rolled oats', category: 'Grains', unit: 'g', qty: 500, step: 100 },
  { id: 'beans', name: 'Baked beans', category: 'Tins', unit: 'tin', qty: 2, step: 1 },
  { id: 'tomato', name: 'Chopped tomatoes', category: 'Tins', unit: 'tin', qty: 1, step: 1 },
  { id: 'chickpea', name: 'Chickpeas', category: 'Tins', unit: 'tin', qty: 1, step: 1 },
  { id: 'curry', name: 'Curry powder', category: 'Spices and more', unit: 'jar', qty: 1, step: 1 },
  { id: 'honey', name: 'Honey', category: 'Spices and more', unit: 'jar', qty: 1, step: 1 },
];

/** Items that expire within this many days count as "use soon". */
export const USE_SOON_DAYS = 3;

export function itemsToUseSoon(items: MockPantryItem[] = pantry): MockPantryItem[] {
  return items
    .filter((item) => item.expiresInDays !== undefined && item.expiresInDays <= USE_SOON_DAYS)
    .sort((a, b) => (a.expiresInDays ?? 0) - (b.expiresInDays ?? 0));
}

/** Home category chips (prototype Home). "South African" is a market-specific chip for ZA. */
export const homeCategories = ['For you', 'Breakfast', 'Under 20 min', 'Vegan', 'South African', 'Kids'] as const;
