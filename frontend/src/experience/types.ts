export interface OrbitEntry {
  id: string;
  label: string;
  title: string;
  description: string;
  choices: string[];
  note: string;
}

/** Only public facts belong here. Never pass personal answers into the shared deck. */
export interface SharedPlanCard {
  id: string;
  category: string;
  title: string;
  subtitle: string;
  detail: string;
  facts: string[];
  accent: "lilac" | "peach" | "mint";
  symbol: "orbit" | "moon" | "spark";
  /** Optional, supplied from public proposal versions only. */
  previousTitle?: string;
  change?: string;
}
