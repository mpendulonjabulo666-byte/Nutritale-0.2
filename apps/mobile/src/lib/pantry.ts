import { USE_SOON_DAYS, type MockPantryItem } from '@/data/mock';

export const ALL_CATEGORY = 'All';
export const USE_SOON_CATEGORY = 'Use soon';

export type PantryBadgeKind = 'soon' | 'out' | 'ok';

/** Quantity shown next to the steppers: "1 bunch", "4", "500g", "2 tins". */
export function formatQty(item: Pick<MockPantryItem, 'unit'>, qty: number): string {
  const unit = item.unit;
  if (!unit) return String(qty);
  if (unit === 'g' || unit === 'L') return `${qty}${unit}`;
  return `${qty} ${unit}${qty === 1 ? '' : 's'}`;
}

/** Quantity after a tap on minus or plus. Never below zero. */
export function nextQty(current: number, step: number, direction: 1 | -1): number {
  return Math.max(0, current + direction * step);
}

export function isUseSoon(item: Pick<MockPantryItem, 'expiresInDays'>): boolean {
  return item.expiresInDays !== undefined && item.expiresInDays <= USE_SOON_DAYS;
}

export function categoryNames(items: MockPantryItem[]): string[] {
  const seen: string[] = [];
  for (const item of items) if (!seen.includes(item.category)) seen.push(item.category);
  return [ALL_CATEGORY, USE_SOON_CATEGORY, ...seen];
}

export function filterByCategory(items: MockPantryItem[], category: string): MockPantryItem[] {
  if (category === ALL_CATEGORY) return items;
  if (category === USE_SOON_CATEGORY) return items.filter(isUseSoon);
  return items.filter((item) => item.category === category);
}

/** Out of stock wins over "use soon". Words always carry the state, never colour alone. */
export function badgeKind(item: Pick<MockPantryItem, 'expiresInDays'>, qty: number): PantryBadgeKind {
  if (qty === 0) return 'out';
  return isUseSoon(item) ? 'soon' : 'ok';
}
