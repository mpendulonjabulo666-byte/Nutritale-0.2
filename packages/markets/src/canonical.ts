import { markets } from './markets';
import type { AllergenId, Market } from './types';

/**
 * The one list every ingredient, recipe and match uses: the UK/EU 14 (owner,
 * 17 Dec 2026). Each market's own words map to and from it.
 */
export const canonicalAllergens: readonly AllergenId[] = markets.find((m) => m.code === 'GB')!.allergenRule.allergens;

/** Market ids and legacy words that are not canonical ids themselves. */
const OTHER_WORDS: Readonly<Record<string, readonly AllergenId[]>> = {
  wheat: ['gluten-cereals'],
  gluten: ['gluten-cereals'],
  dairy: ['milk'],
  nuts: ['tree-nuts'],
  soy: ['soybeans'],
  shellfish: ['crustaceans', 'molluscs'],
};

/** Canonical ids for one word. Throws on a word we do not know: never drop an allergen. */
export function toCanonical(word: string): readonly AllergenId[] {
  if ((canonicalAllergens as readonly string[]).includes(word)) return [word as AllergenId];
  const mapped = OTHER_WORDS[word];
  if (!mapped) throw new Error(`unknown allergen word: ${word}`);
  return mapped;
}

/**
 * Canonical ids in a market's words. `listed` are named by that market's law.
 * `other` are still shown: a person's allergy does not follow the law.
 */
export function forMarket(ids: readonly AllergenId[], market: Market): { listed: AllergenId[]; other: AllergenId[] } {
  const law = market.allergenRule.allergens;
  const listed = new Set<AllergenId>();
  const other: AllergenId[] = [];
  for (const id of ids) {
    if (law.includes(id)) listed.add(id);
    else if (id === 'gluten-cereals' && law.includes('wheat')) {
      // US law names only wheat. Show it, and keep the wider group too (rye, barley).
      listed.add('wheat');
      other.push(id);
    } else other.push(id);
  }
  return { listed: [...listed], other };
}
