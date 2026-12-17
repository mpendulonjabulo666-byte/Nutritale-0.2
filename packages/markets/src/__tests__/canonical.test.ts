import { describe, expect, it } from 'vitest';
import { canonicalAllergens, forMarket, toCanonical } from '../canonical';
import { markets } from '../markets';

describe('canonical allergens', () => {
  it('is the 14 UK/EU groups', () => {
    expect(canonicalAllergens).toHaveLength(14);
  });

  it('maps every market id to the canonical list', () => {
    for (const market of markets) {
      for (const id of market.allergenRule.allergens) {
        for (const mapped of toCanonical(id)) expect(canonicalAllergens).toContain(mapped);
      }
    }
  });

  it.each([['dairy', 'milk'], ['nuts', 'tree-nuts'], ['soy', 'soybeans'], ['gluten', 'gluten-cereals'], ['wheat', 'gluten-cereals']])(
    'maps %s to %s', (word, id) => expect(toCanonical(word)).toContain(id),
  );

  it('keeps peanuts separate from tree nuts', () => {
    expect(toCanonical('peanuts')).toEqual(['peanuts']);
  });

  it('refuses an unknown word instead of dropping it', () => {
    expect(() => toCanonical('dust')).toThrow(/unknown/);
  });

  it('shows gluten cereals as wheat in the US without losing the wider group', () => {
    const us = markets.find((m) => m.code === 'US')!;
    expect(forMarket(['gluten-cereals', 'sesame', 'celery'], us)).toEqual({
      listed: ['wheat', 'sesame'], other: ['gluten-cereals', 'celery'],
    });
  });
});
