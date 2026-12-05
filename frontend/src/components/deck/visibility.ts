import type { CardBack, CardFace, CardVisibleScope } from "./types";

export interface ScopedCardPart {
  visibleScope: CardVisibleScope;
}

export function canViewCardPart(part: ScopedCardPart, viewer: CardVisibleScope): boolean {
  return viewer === "self" || part.visibleScope === "public";
}

export function projectCardFaces(
  item: { face: CardFace; back?: CardBack },
  viewer: CardVisibleScope,
): { face: CardFace | null; back: CardBack | null } {
  return {
    face: canViewCardPart(item.face, viewer) ? item.face : null,
    back: item.back && canViewCardPart(item.back, viewer) ? item.back : null,
  };
}