/** Print the catalogue kept in the repo as JSON, for tools/recipe_validator.py. No database. */
import { seedCatalogue } from '../../../packages/catalogue-search/src/index.js';
import { buildAdditionDocuments, buildCatalogueDocuments } from '../src/db/catalogueExpansionPlan.js';

const all = [...seedCatalogue, ...buildCatalogueDocuments(), ...buildAdditionDocuments()].map(({ id, names, category, aliases }) => ({ id, names, category, aliases }));
console.log(JSON.stringify(all));
