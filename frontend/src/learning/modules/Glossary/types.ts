export interface GlossaryTerm {
  term: string;
  definition: string;
  synonyms?: string[];
  linkedRoutes?: string[];
}

export interface GlossaryResponse {
  terms: GlossaryTerm[];
}

export interface BookmarkToggleResponse {
  learner_id: string;
  entity_type: string;
  entity_id: string;
  bookmarked: boolean;
}
