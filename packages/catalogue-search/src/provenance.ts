/**
 * Provenance: where a record came from, under what licence, and whether a
 * person has reviewed it. Implements DB-2 of docs/DATABASE_PLAN.md
 * (section 5 fields, section 4 `data_sources` register). No database here.
 */

/** Market a record applies to. '*' = every market. */
export type Market = 'ZA' | 'GB' | 'US' | '*';

/**
 * Lower is more trusted. PROPOSED scale (DATABASE_PLAN.md section 5, CONFIRM?):
 * 1 NutriTale own, 2 government table, 3 open recipe pool rewritten and
 * reviewed, 4 community database, 5 live third-party API.
 *
 * SAFETY: allergen decisions must read `verified` (a person reviewed the
 * record), never `trustRank`. A rank describes the source, not the record:
 * an unreviewed NutriTale entry is still rank 1.
 */
export type TrustRank = 1 | 2 | 3 | 4 | 5;

/** ISO date, YYYY-MM-DD. */
export type IsoDate = string;

/** The section 5 fields every imported or hand-made record carries. */
export interface Provenance {
  /** Id of an entry in the `dataSources` register. */
  sourceId: string;
  /** Where inside the source: a URL, an id, or a repository path and commit. */
  sourceRef: string;
  /** Licence name as the source states it. */
  licence: string;
  /** Exact text to show, if the licence needs one. Empty string if none. */
  attribution: string;
  retrievedAt: IsoDate;
  trustRank: TrustRank;
  /** A person has reviewed it. Imports start as false. */
  verified: boolean;
  verifiedBy: string | null;
  verifiedAt: IsoDate | null;
  market: Market;
  updatedAt: IsoDate;
}

export type DataSourceStatus = 'active' | 'planned' | 'waiting' | 'excluded';

/** One entry per data source. Switching a source off is one change here. */
export interface DataSource {
  id: string;
  name: string;
  licence: string;
  /** Link to the source's terms. Null for NutriTale's own data. */
  termsUrl: string | null;
  /** Date the terms were last read. Null when there are no outside terms. */
  termsReadAt: IsoDate | null;
  /** What may be stored and for how long. */
  cachingRule: string;
  /** Exact attribution text to show. Empty string if none. */
  attribution: string;
  /** Trust rank every record from this source gets. */
  trustRank: TrustRank;
  status: DataSourceStatus;
}

/**
 * The register. Only sources the code actually uses are listed; each outside
 * source (USDA, CoFID, ...) is added by the step that builds on it, after its
 * terms are re-read that day (DATABASE_PLAN.md section 6).
 */
export const dataSources: readonly DataSource[] = [
  {
    id: 'nutritale-own',
    name: 'NutriTale own data',
    licence: 'NutriTale-own',
    termsUrl: null,
    termsReadAt: null,
    cachingRule: 'No limit: owned by NutriTale.',
    attribution: '',
    trustRank: 1,
    status: 'active',
  },
];

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;
const MARKETS: readonly string[] = ['ZA', 'GB', 'US', '*'];
const REQUIRED: readonly (keyof Provenance)[] = [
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
];

/**
 * True only for a real calendar date in YYYY-MM-DD form. Date.parse alone is
 * not enough: JavaScript rolls '2026-02-31' over to 3 March instead of
 * rejecting it, so the parts must survive a round trip unchanged.
 */
function isIsoDate(v: unknown): boolean {
  if (typeof v !== 'string' || !ISO_DATE.test(v)) return false;
  const [y, m, d] = v.split('-').map(Number) as [number, number, number];
  const date = new Date(Date.UTC(y, m - 1, d));
  return date.getUTCFullYear() === y && date.getUTCMonth() === m - 1 && date.getUTCDate() === d;
}

/**
 * Checks one record at run time (data from a file or a database is not
 * type-checked). Returns a list of problems; an empty list means it passes.
 */
export function provenanceProblems(
  record: unknown,
  register: readonly DataSource[] = dataSources,
): string[] {
  if (typeof record !== 'object' || record === null) return ['not an object'];
  const r = record as Record<string, unknown>;
  const problems: string[] = [];

  for (const key of REQUIRED) {
    if (!(key in r) || r[key] === undefined) problems.push(`missing ${key}`);
  }
  if (problems.length > 0) return problems;

  const source = register.find((s) => s.id === r.sourceId);
  if (!source) problems.push(`unknown sourceId '${String(r.sourceId)}'`);
  else if (source.status === 'excluded') problems.push(`source '${source.id}' is excluded`);

  if (typeof r.sourceRef !== 'string' || r.sourceRef.trim() === '') problems.push('empty sourceRef');
  if (typeof r.licence !== 'string' || r.licence.trim() === '') problems.push('empty licence');
  if (typeof r.attribution !== 'string') problems.push('attribution is not a string');
  if (source && source.attribution !== '' && r.attribution === '') {
    problems.push('attribution required by source but empty');
  }
  if (!isIsoDate(r.retrievedAt)) problems.push('retrievedAt is not YYYY-MM-DD');
  if (!isIsoDate(r.updatedAt)) problems.push('updatedAt is not YYYY-MM-DD');
  if (![1, 2, 3, 4, 5].includes(r.trustRank as number)) problems.push('trustRank not 1 to 5');
  else if (source && r.trustRank !== source.trustRank) {
    problems.push(`trustRank ${String(r.trustRank)} differs from source rank ${source.trustRank}`);
  }
  if (!MARKETS.includes(r.market as string)) problems.push(`unknown market '${String(r.market)}'`);

  if (typeof r.verified !== 'boolean') problems.push('verified is not a boolean');
  else if (r.verified) {
    if (typeof r.verifiedBy !== 'string' || r.verifiedBy.trim() === '') {
      problems.push('verified without verifiedBy');
    }
    if (!isIsoDate(r.verifiedAt)) problems.push('verified without a valid verifiedAt');
  } else if (r.verifiedBy !== null || r.verifiedAt !== null) {
    problems.push('not verified but verifiedBy or verifiedAt is set');
  }

  return problems;
}
