import type { CatalogueRecord, Ingredient } from '../types.js';
import type { Provenance } from '../provenance.js';

/**
 * Seed catalogue: common ingredients with the names people actually use in
 * South Africa (en-ZA), the UK (en-GB) and the US (en-US).
 * Rules for this file:
 * - Only names in real everyday use. If unsure, leave it out.
 * - Substitute notes are cooking advice only, never health claims.
 * - To add a locale or language, add `names` keys and aliases. No code change.
 * - Every entry is NutriTale's own data and carries the provenance below
 *   (docs/DATABASE_PLAN.md, DB-2). None is verified yet: a person must review
 *   an entry before `verified` becomes true. Override per entry when it is.
 */
const ownSeed: Provenance = {
  sourceId: 'nutritale-own',
  sourceRef: 'packages/catalogue-search/src/seed/catalogue.ts',
  licence: 'NutriTale-own',
  attribution: '',
  // Date this file's entries were last changed in git (commit 5482955).
  retrievedAt: '2026-11-22',
  trustRank: 1,
  verified: false,
  verifiedBy: null,
  verifiedAt: null,
  market: '*',
  updatedAt: '2026-11-22',
};

const entries: (Ingredient & Partial<Provenance>)[] = [
  {
    id: 'coriander',
    names: { '*': 'Coriander', 'en-US': 'Cilantro' },
    category: 'Herbs',
    aliases: [
      { locale: 'en-ZA', term: 'dhania' },
      { locale: '*', term: 'coriander leaves' },
      { locale: 'en-GB', term: 'fresh coriander' },
    ],
    substitutes: [{ id: 'parsley', note: 'Different flavour, but gives the same fresh green finish.' }],
  },
  {
    id: 'parsley',
    names: { '*': 'Parsley' },
    category: 'Herbs',
    aliases: [{ locale: '*', term: 'flat-leaf parsley' }],
    substitutes: [{ id: 'coriander', note: 'Stronger flavour; use a little less.' }],
  },
  {
    id: 'aubergine',
    names: { '*': 'Aubergine', 'en-ZA': 'Brinjal', 'en-US': 'Eggplant' },
    category: 'Produce',
    aliases: [],
    substitutes: [{ id: 'courgette', note: 'Softer and quicker to cook; good in stews and roasts.' }],
  },
  {
    id: 'courgette',
    names: { '*': 'Courgette', 'en-ZA': 'Baby marrow', 'en-US': 'Zucchini' },
    category: 'Produce',
    aliases: [],
    substitutes: [{ id: 'aubergine', note: 'Needs longer cooking; salt and drain first if you like.' }],
  },
  {
    id: 'maize-meal',
    names: { '*': 'Maize meal' },
    category: 'Grains',
    aliases: [
      { locale: 'en-ZA', term: 'mealie meal' },
      { locale: 'en-ZA', term: 'mielie meal' },
      { locale: 'en-US', term: 'cornmeal' },
    ],
    substitutes: [{ id: 'polenta', note: 'Coarser and usually yellow; cooks the same way.' }],
  },
  {
    id: 'polenta',
    names: { '*': 'Polenta' },
    category: 'Grains',
    aliases: [],
    substitutes: [{ id: 'maize-meal', note: 'Finer and white; stir often so it does not lump.' }],
  },
  {
    id: 'samp',
    names: { '*': 'Samp' },
    category: 'Grains',
    aliases: [{ locale: 'en-ZA', term: 'stamp mielies' }],
    substitutes: [],
  },
  {
    id: 'rolled-oats',
    names: { '*': 'Rolled oats' },
    category: 'Grains',
    aliases: [
      { locale: '*', term: 'oats' },
      { locale: 'en-GB', term: 'porridge oats' },
      { locale: 'en-US', term: 'old-fashioned oats' },
    ],
    substitutes: [],
  },
  {
    id: 'plain-flour',
    names: { '*': 'Plain flour', 'en-ZA': 'Cake flour', 'en-US': 'All-purpose flour' },
    category: 'Baking',
    aliases: [],
    substitutes: [
      { id: 'self-raising-flour', note: 'Already has raising agent in it; leave out the baking powder.' },
    ],
  },
  {
    id: 'self-raising-flour',
    names: { '*': 'Self-raising flour', 'en-US': 'Self-rising flour' },
    category: 'Baking',
    aliases: [],
    substitutes: [
      { id: 'plain-flour', note: 'Add about 2 teaspoons of baking powder per cup of flour.' },
    ],
  },
  {
    id: 'bicarbonate-of-soda',
    names: { '*': 'Bicarbonate of soda', 'en-US': 'Baking soda' },
    category: 'Baking',
    aliases: [
      { locale: 'en-ZA', term: 'bicarb' },
      { locale: 'en-GB', term: 'bicarb' },
    ],
    substitutes: [
      { id: 'baking-powder', note: 'Use about three times as much; the bake may taste and brown a little differently.' },
    ],
  },
  {
    id: 'baking-powder',
    names: { '*': 'Baking powder' },
    category: 'Baking',
    aliases: [],
    substitutes: [],
  },
  {
    id: 'icing-sugar',
    names: { '*': 'Icing sugar', 'en-US': 'Powdered sugar' },
    category: 'Baking',
    aliases: [{ locale: 'en-US', term: "confectioners' sugar" }],
    substitutes: [],
  },
  {
    id: 'caster-sugar',
    names: { '*': 'Caster sugar', 'en-ZA': 'Castor sugar', 'en-US': 'Superfine sugar' },
    category: 'Baking',
    aliases: [],
    substitutes: [{ id: 'white-sugar', note: 'Coarser; blitz it in a blender for a few seconds first.' }],
  },
  {
    id: 'white-sugar',
    names: { '*': 'White sugar', 'en-US': 'Granulated sugar' },
    category: 'Baking',
    aliases: [{ locale: '*', term: 'sugar' }],
    substitutes: [],
  },
  {
    id: 'beef-mince',
    names: { '*': 'Beef mince', 'en-US': 'Ground beef' },
    category: 'Meat',
    aliases: [
      { locale: 'en-ZA', term: 'mince' },
      { locale: 'en-GB', term: 'mince' },
      { locale: 'en-GB', term: 'minced beef' },
    ],
    substitutes: [{ id: 'brown-lentils', note: 'Meat-free swap for bolognaise or cottage pie; cook until soft.' }],
  },
  {
    id: 'prawns',
    names: { '*': 'Prawns', 'en-US': 'Shrimp' },
    category: 'Seafood',
    aliases: [],
    substitutes: [],
  },
  {
    id: 'pilchards',
    names: { '*': 'Pilchards' },
    category: 'Tins',
    aliases: [],
    substitutes: [{ id: 'sardines', note: 'Smaller fish with a similar taste.' }],
  },
  {
    id: 'sardines',
    names: { '*': 'Sardines' },
    category: 'Tins',
    aliases: [],
    substitutes: [{ id: 'pilchards', note: 'Bigger fish, usually in tomato sauce.' }],
  },
  {
    id: 'eggs',
    names: { '*': 'Eggs' },
    category: 'Dairy and eggs',
    aliases: [],
    substitutes: [],
  },
  {
    id: 'milk',
    names: { '*': 'Milk' },
    category: 'Dairy and eggs',
    aliases: [
      { locale: '*', term: 'full cream milk' },
      { locale: '*', term: 'whole milk' },
      { locale: 'en-GB', term: 'semi-skimmed milk' },
    ],
    substitutes: [{ id: 'plain-yoghurt', note: 'Thin with water for baking; it adds a mild tang.' }],
  },
  {
    id: 'butter',
    names: { '*': 'Butter' },
    category: 'Dairy and eggs',
    aliases: [],
    substitutes: [{ id: 'vegetable-oil', note: 'For frying; for baking use about three quarters of the amount.' }],
  },
  {
    id: 'amasi',
    names: { '*': 'Amasi' },
    category: 'Dairy and eggs',
    aliases: [{ locale: 'en-ZA', term: 'maas' }],
    substitutes: [
      { id: 'buttermilk', note: 'Thinner and a little less sour.' },
      { id: 'plain-yoghurt', note: 'Thicker; stir in a splash of milk.' },
    ],
  },
  {
    id: 'buttermilk',
    names: { '*': 'Buttermilk' },
    category: 'Dairy and eggs',
    aliases: [],
    substitutes: [{ id: 'plain-yoghurt', note: 'Thin with a little milk until pourable.' }],
  },
  {
    id: 'plain-yoghurt',
    names: { '*': 'Plain yoghurt', 'en-US': 'Plain yogurt' },
    category: 'Dairy and eggs',
    aliases: [
      { locale: '*', term: 'yoghurt' },
      { locale: '*', term: 'yogurt' },
    ],
    substitutes: [{ id: 'buttermilk', note: 'Runnier; works in marinades and batters.' }],
  },
  {
    id: 'vegetable-oil',
    names: { '*': 'Vegetable oil' },
    category: 'Pantry',
    aliases: [{ locale: '*', term: 'cooking oil' }],
    substitutes: [],
  },
  {
    id: 'chickpeas',
    names: { '*': 'Chickpeas' },
    category: 'Legumes',
    aliases: [{ locale: 'en-US', term: 'garbanzo beans' }],
    substitutes: [{ id: 'red-kidney-beans', note: 'Softer and earthier; good in curries and stews.' }],
  },
  {
    id: 'sugar-beans',
    names: { '*': 'Sugar beans' },
    category: 'Legumes',
    aliases: [],
    substitutes: [{ id: 'red-kidney-beans', note: 'Firmer skin; cook the same way.' }],
  },
  {
    id: 'red-kidney-beans',
    names: { '*': 'Red kidney beans' },
    category: 'Legumes',
    aliases: [{ locale: '*', term: 'kidney beans' }],
    substitutes: [{ id: 'sugar-beans', note: 'Creamier; cook the same way.' }],
  },
  {
    id: 'brown-lentils',
    names: { '*': 'Brown lentils' },
    category: 'Legumes',
    aliases: [{ locale: '*', term: 'lentils' }],
    substitutes: [],
  },
  {
    id: 'tomatoes',
    names: { '*': 'Tomatoes' },
    category: 'Produce',
    aliases: [],
    substitutes: [{ id: 'chopped-tomatoes', note: 'Use about one tin for four fresh tomatoes.' }],
  },
  {
    id: 'chopped-tomatoes',
    names: { '*': 'Chopped tomatoes', 'en-US': 'Canned diced tomatoes' },
    category: 'Tins',
    aliases: [
      { locale: 'en-ZA', term: 'tinned tomatoes' },
      { locale: 'en-GB', term: 'tinned tomatoes' },
      { locale: 'en-US', term: 'canned tomatoes' },
    ],
    substitutes: [{ id: 'tomatoes', note: 'Chop fresh tomatoes and cook a little longer.' }],
  },
  {
    id: 'onion',
    names: { '*': 'Onion' },
    category: 'Produce',
    aliases: [],
    substitutes: [{ id: 'spring-onion', note: 'Milder; add near the end of cooking.' }],
  },
  {
    id: 'spring-onion',
    names: { '*': 'Spring onion', 'en-US': 'Scallion' },
    category: 'Produce',
    aliases: [{ locale: 'en-US', term: 'green onion' }],
    substitutes: [{ id: 'onion', note: 'Stronger; use less and chop finely.' }],
  },
  {
    id: 'garlic',
    names: { '*': 'Garlic' },
    category: 'Produce',
    aliases: [],
    substitutes: [],
  },
  {
    id: 'potato',
    names: { '*': 'Potato' },
    category: 'Produce',
    aliases: [],
    substitutes: [{ id: 'sweet-potato', note: 'Sweeter and softer; cooks a little faster.' }],
  },
  {
    id: 'sweet-potato',
    names: { '*': 'Sweet potato' },
    category: 'Produce',
    aliases: [],
    substitutes: [{ id: 'butternut-squash', note: 'Similar sweetness; roasts and mashes the same way.' }],
  },
  {
    id: 'butternut-squash',
    names: { '*': 'Butternut squash', 'en-ZA': 'Butternut' },
    category: 'Produce',
    aliases: [],
    substitutes: [
      { id: 'pumpkin', note: 'Wetter; roast it to drive off water.' },
      { id: 'sweet-potato', note: 'Denser; cooks in about the same time.' },
    ],
  },
  {
    id: 'pumpkin',
    names: { '*': 'Pumpkin' },
    category: 'Produce',
    aliases: [],
    substitutes: [{ id: 'butternut-squash', note: 'Sweeter and drier.' }],
  },
  {
    id: 'spinach',
    names: { '*': 'Spinach' },
    category: 'Produce',
    aliases: [],
    substitutes: [{ id: 'rocket', note: 'Peppery; use raw or add at the very end.' }],
  },
  {
    id: 'rocket',
    names: { '*': 'Rocket', 'en-US': 'Arugula' },
    category: 'Produce',
    aliases: [],
    substitutes: [{ id: 'spinach', note: 'Milder and less peppery.' }],
  },
  {
    id: 'bell-pepper',
    names: { '*': 'Bell pepper' },
    category: 'Produce',
    aliases: [
      { locale: '*', term: 'capsicum' },
      { locale: 'en-GB', term: 'red pepper' },
      { locale: 'en-ZA', term: 'sweet pepper' },
      { locale: 'en-ZA', term: 'green pepper' },
    ],
    substitutes: [],
  },
  {
    id: 'chilli',
    names: { '*': 'Chilli', 'en-US': 'Chili pepper' },
    category: 'Produce',
    aliases: [
      { locale: '*', term: 'chillies' },
      { locale: 'en-US', term: 'chili' },
      { locale: '*', term: 'chilli pepper' },
    ],
    substitutes: [{ id: 'jalapeno', note: 'Usually milder; taste and adjust.' }],
  },
  {
    id: 'jalapeno',
    names: { '*': 'Jalapeño' },
    category: 'Produce',
    aliases: [],
    substitutes: [{ id: 'chilli', note: 'Can be hotter; start with less.' }],
  },
  {
    id: 'rooibos',
    names: { '*': 'Rooibos' },
    category: 'Drinks',
    aliases: [
      { locale: '*', term: 'rooibos tea' },
      { locale: 'en-GB', term: 'redbush tea' },
    ],
    substitutes: [],
  },
];

export const catalogue: CatalogueRecord[] = entries.map((e) => ({ ...ownSeed, ...e }));
