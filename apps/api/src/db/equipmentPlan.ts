/** The owner's starting equipment list (17 Dec 2026). No photos yet: assetId is null. */
import { provenanceProblems } from '../../../../packages/catalogue-search/src/index.js';

const indoor = [
  "Chef's knife", 'Chopping board', 'Frying pan', 'Saucepan with lid', 'Large pot', 'Baking tray', 'Oven', 'Stovetop',
  'Mixing bowls', 'Measuring cups and spoons', 'Kitchen scale', 'Whisk', 'Wooden spoon', 'Spatula', 'Tongs',
  'Colander or sieve', 'Grater', 'Blender', 'Microwave', 'Pressure cooker', 'Steamer or rice cooker', 'Air fryer',
  'Food processor', 'Oven dish (casserole)',
];
const outdoor = ['Braai grill', 'Potjie', 'Camp stove', 'Skewers', 'Open-fire grate', 'Dutch oven'];

const slug = (name: string) => name.toLowerCase().replace(/'/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

export function buildEquipmentDocuments() {
  const documents = [...indoor.map((n) => ['Indoor', n] as const), ...outdoor.map((n) => ['Outdoor', n] as const)].map(
    ([category, name]) => ({
      id: slug(name),
      names: { '*': name },
      category,
      assetId: null,
      sourceId: 'nutritale-own',
      sourceRef: "owner's equipment list, 17 Dec 2026",
      licence: 'NutriTale own, unreviewed',
      attribution: '',
      retrievedAt: '2026-12-17',
      trustRank: 1 as const,
      verified: false,
      verifiedBy: null,
      verifiedAt: null,
      market: '*' as const,
      updatedAt: '2026-12-17',
    }),
  );
  if (new Set(documents.map((d) => d.id)).size !== documents.length) throw new Error('duplicate equipment ids');
  if (documents.some((d) => provenanceProblems(d).length > 0)) throw new Error('equipment fails the provenance check');
  return documents;
}
