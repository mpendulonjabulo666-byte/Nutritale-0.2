import { describe, expect, it } from 'vitest';
import { buildEquipmentDocuments } from '../db/equipmentPlan.js';

describe('equipment list', () => {
  const docs = buildEquipmentDocuments();

  it('has 24 indoor and 6 outdoor items, all unverified and without a photo', () => {
    expect(docs.filter((d) => d.category === 'Indoor')).toHaveLength(24);
    expect(docs.filter((d) => d.category === 'Outdoor')).toHaveLength(6);
    expect(docs.filter((d) => d.verified || d.assetId !== null)).toEqual([]);
  });
});
