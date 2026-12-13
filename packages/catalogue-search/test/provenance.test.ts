import { describe, expect, it } from 'vitest';
import {
  dataSources,
  provenanceProblems,
  seedCatalogue,
  type DataSource,
  type Provenance,
} from '../src/index.js';

const good: Provenance = {
  sourceId: 'nutritale-own',
  sourceRef: 'packages/catalogue-search/src/seed/catalogue.ts',
  licence: 'NutriTale-own',
  attribution: '',
  retrievedAt: '2026-11-22',
  trustRank: 1,
  verified: false,
  verifiedBy: null,
  verifiedAt: null,
  market: '*',
  updatedAt: '2026-11-22',
};

describe('seed catalogue provenance (DB-2 finish line)', () => {
  it('every seed entry passes the provenance check', () => {
    const failures = seedCatalogue
      .map((i) => ({ id: i.id, problems: provenanceProblems(i) }))
      .filter((f) => f.problems.length > 0);
    expect(failures).toEqual([]);
  });

  it('every seed entry is tagged nutritale-own and unverified', () => {
    for (const i of seedCatalogue) {
      expect(i.sourceId).toBe('nutritale-own');
      expect(i.verified).toBe(false);
    }
  });

  it('the seed has 45 entries (the plan counted 80 id lines: 45 entries + 35 substitute links)', () => {
    expect(seedCatalogue).toHaveLength(45);
  });
});

describe('data_sources register', () => {
  it('has unique ids and contains nutritale-own', () => {
    const ids = dataSources.map((s) => s.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(ids).toContain('nutritale-own');
  });
});

describe('provenanceProblems catches planted faults', () => {
  it('passes a good record', () => {
    expect(provenanceProblems(good)).toEqual([]);
  });

  it.each([
    'sourceId',
    'sourceRef',
    'licence',
    'attribution',
    'retrievedAt',
    'trustRank',
    'verified',
    'verifiedBy',
    'verifiedAt',
    'market',
    'updatedAt',
  ] as const)('flags a missing %s', (key) => {
    const { [key]: _dropped, ...rest } = good;
    expect(provenanceProblems(rest)).toContain(`missing ${key}`);
  });

  it('flags a seed-shaped entry with no provenance at all', () => {
    const bare = { id: 'x', names: { '*': 'X' }, category: 'Test', aliases: [], substitutes: [] };
    expect(provenanceProblems(bare)).toHaveLength(11);
  });

  it('flags an unknown source', () => {
    expect(provenanceProblems({ ...good, sourceId: 'made-up' })).toContain(
      "unknown sourceId 'made-up'",
    );
  });

  it('flags an excluded source', () => {
    const reg: DataSource[] = [{ ...dataSources[0]!, id: 'grimgrains', status: 'excluded' }];
    expect(provenanceProblems({ ...good, sourceId: 'grimgrains' }, reg)).toContain(
      "source 'grimgrains' is excluded",
    );
  });

  it('flags empty licence and sourceRef', () => {
    const p = provenanceProblems({ ...good, licence: ' ', sourceRef: '' });
    expect(p).toContain('empty licence');
    expect(p).toContain('empty sourceRef');
  });

  it('flags missing attribution when the source requires it', () => {
    const reg: DataSource[] = [
      { ...dataSources[0]!, id: 'usda', trustRank: 2, attribution: 'Source: FoodData Central' },
    ];
    expect(provenanceProblems({ ...good, sourceId: 'usda', trustRank: 2 }, reg)).toContain(
      'attribution required by source but empty',
    );
  });

  it('flags bad dates, trust rank and market', () => {
    const p = provenanceProblems({
      ...good,
      retrievedAt: '22 Nov 2026',
      updatedAt: '2026-13-45',
      trustRank: 7,
      market: 'FR',
    });
    expect(p).toContain('retrievedAt is not YYYY-MM-DD');
    expect(p).toContain('updatedAt is not YYYY-MM-DD');
    expect(p).toContain('trustRank not 1 to 5');
    expect(p).toContain("unknown market 'FR'");
  });

  it('flags calendar dates that do not exist', () => {
    const p = provenanceProblems({ ...good, retrievedAt: '2026-02-31', updatedAt: '2026-04-31' });
    expect(p).toContain('retrievedAt is not YYYY-MM-DD');
    expect(p).toContain('updatedAt is not YYYY-MM-DD');
    expect(provenanceProblems({ ...good, retrievedAt: '2027-02-29' })).toContain(
      'retrievedAt is not YYYY-MM-DD',
    );
  });

  it('accepts real edge dates, including a leap day', () => {
    expect(
      provenanceProblems({ ...good, retrievedAt: '2028-02-29', updatedAt: '2026-12-31' }),
    ).toEqual([]);
  });

  it('flags a trust rank that differs from its source', () => {
    expect(provenanceProblems({ ...good, trustRank: 3 })).toContain(
      'trustRank 3 differs from source rank 1',
    );
  });

  it('flags verified without a reviewer or date', () => {
    const p = provenanceProblems({ ...good, verified: true });
    expect(p).toContain('verified without verifiedBy');
    expect(p).toContain('verified without a valid verifiedAt');
  });

  it('flags a reviewer set on an unverified record', () => {
    expect(provenanceProblems({ ...good, verifiedBy: 'someone' })).toContain(
      'not verified but verifiedBy or verifiedAt is set',
    );
  });

  it('passes a properly verified record', () => {
    expect(
      provenanceProblems({ ...good, verified: true, verifiedBy: 'owner', verifiedAt: '2026-12-13' }),
    ).toEqual([]);
  });

  it('rejects non-objects', () => {
    expect(provenanceProblems(null)).toEqual(['not an object']);
  });
});
