export type CardAccent = "lilac" | "peach" | "mint";

export type CardVisibleScope = "public" | "self";

export interface CardFace {
  primaryLabel: string;
  keyFacts: string[];
  visibleScope: CardVisibleScope;
}

export interface CardBack {
  detailGroups: string[];
  visibleScope: CardVisibleScope;
}

export interface XpCardDeckItem {
  cardKey: string;
  title: string;
}

export interface ScenarioEntry {
  key: string;
  label: string;
  blurb: string;
  emoji?: string;
  meta?: string;
}

export interface CardDeckItem {
  cardKey: string;
  title: string;
  category: string;
  headlineFacts: string[];
  detailFacts: string[];
  flippable: boolean;
  accent: CardAccent;
  face: CardFace;
  back?: CardBack;
}