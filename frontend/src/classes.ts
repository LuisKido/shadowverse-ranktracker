/** Class names by the site's class_id; 0 is neutral. */
export const CLASS_NAMES: Record<number, string> = {
  0: "Neutral",
  1: "Forestcraft",
  2: "Swordcraft",
  3: "Runecraft",
  4: "Dragoncraft",
  5: "Abysscraft",
  6: "Havencraft",
  7: "Portalcraft",
};

export function className(classId: number): string {
  return CLASS_NAMES[classId] ?? `Clase ${classId}`;
}

/** CSS-friendly class name, used to pick the class colour token (e.g. --class-sword). */
export function classSlug(classId: number): string {
  return (CLASS_NAMES[classId] ?? "neutral").toLowerCase().replace("craft", "");
}
