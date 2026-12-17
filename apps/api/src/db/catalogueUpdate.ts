/** Pure checks used by scripts/db-expand-catalogue.ts. No database here. */
import { ingredientIdFor } from './recipeImportPlan.js';

export interface Line {
  name: string;
  ingredientId: string | null;
}

export interface StoredRecipe {
  verified: boolean;
  ingredients: Line[];
}

export const missingCollections = (present: readonly string[], needed: readonly string[]) =>
  needed.filter((name) => !present.includes(name));

/** Set line ids to what the map says now. Reviewed recipes are never touched, and no id is removed. */
export function planLineUpdates<T extends StoredRecipe>(recipes: readonly T[]) {
  let filled = 0;
  let changed = 0;
  const updates = recipes
    .filter((r) => r.verified === false)
    .flatMap((recipe) => {
      let touched = false;
      const after = recipe.ingredients.map((line) => {
        const id = ingredientIdFor(line.name) ?? line.ingredientId;
        if (id === line.ingredientId) return line;
        touched = true;
        if (line.ingredientId) changed += 1;
        else filled += 1;
        return { ...line, ingredientId: id };
      });
      return touched ? [{ recipe, after }] : [];
    });
  return { updates, filled, changed };
}

export function readBackProblems(r: { expected: string[]; known: ReadonlySet<string>; verified: number; orphans: number }) {
  const absent = r.expected.filter((id) => !r.known.has(id));
  return [
    ...(absent.length > 0 ? [`${absent.length} ingredients are not in the database`] : []),
    ...(r.verified > 0 ? [`${r.verified} ingredients are marked verified`] : []),
    ...(r.orphans > 0 ? [`${r.orphans} line ids match no ingredient`] : []),
  ];
}
