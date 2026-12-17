/** Shape returned by the backend POST /gloss endpoint. */

export interface GlossItem {
  kind: "sign" | "unknown";
  gloss: string;
  /** The English words this gloss came from. */
  source: string;
}

export interface TranslationResult {
  original_text: string;
  normalized_text: string;
  is_question: boolean;
  items: GlossItem[];
  glosses: string[];
  dropped_words: string[];
  unknown_words: string[];
  rules_applied: string[];
  /** False while the grammar rules have not been validated by an ISL expert. */
  rules_validated: boolean;
  fully_supported: boolean;
}