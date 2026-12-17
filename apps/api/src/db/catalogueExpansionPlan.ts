/**
 * DB-5: catalogue entries proposed from the legacy recipe lines, and the map
 * from a recipe line name to a catalogue id (catalogueExpansion.json).
 *
 * The merges, categories and market names are AI-written and unreviewed, so
 * every entry is verified: false. No substitutes (owner, 17 Dec 2026). Line
 * names map recipe lines only; they are not search aliases.
 */
import { provenanceProblems, seedCatalogue } from '../../../../packages/catalogue-search/src/index.js';
import expansion from './catalogueExpansion.json' with { type: 'json' };
import additions from './catalogueAdditions.json' with { type: 'json' };

export const lineMap: ReadonlyMap<string, string> = new Map(Object.entries(expansion.lineMap));

const toDocument = (e: { id: string; names: Record<string, string | undefined>; category: string; aliases: { locale: string; term: string }[] }, file: string) => ({
  ...e,
    substitutes: [],
    authorship: 'AI-written',
    sourceId: 'nutritale-own',
    sourceRef: `apps/api/src/db/${file}#${e.id}`,
    licence: 'NutriTale own, unreviewed',
    attribution: '',
    retrievedAt: '2026-12-17',
    trustRank: 1 as const,
    verified: false,
    verifiedBy: null,
    verifiedAt: null,
    market: '*' as const,
    updatedAt: '2026-12-17',
});

/** Ingredients added for drafted recipes (job 5), after the validator's duplicate check. */
export const buildAdditionDocuments = () =>
  (additions as Parameters<typeof toDocument>[0][]).map((e) => toDocument(e, 'catalogueAdditions.json'));

export function buildCatalogueDocuments() {
  const documents = expansion.entries.map((e) => toDocument(e, 'catalogueExpansion.json'));

  const ids = [...seedCatalogue, ...documents].map((d) => d.id);
  if (new Set(ids).size !== ids.length) throw new Error('duplicate catalogue ids');
  const unknown = [...lineMap.values()].filter((id) => !ids.includes(id));
  if (unknown.length > 0) throw new Error(`line map points at unknown ids: ${unknown.join(', ')}`);
  const bad = documents.filter((d) => provenanceProblems(d).length > 0);
  if (bad.length > 0) throw new Error(`entries fail the provenance check: ${bad.map((d) => d.id).join(', ')}`);
  return documents;
}
