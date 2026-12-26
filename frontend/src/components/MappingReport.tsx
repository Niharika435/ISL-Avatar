import type { TranslationResult } from "../types/translation";

interface MappingReportProps {
  translation: TranslationResult;
}

function list(words: string[]): string {
  return words.join(", ");
}

/** Shows how the sentence was understood and what was changed, so mistakes are visible (PRD Section 4, B). */
export default function MappingReport({ translation }: MappingReportProps) {
  return (
    <section aria-label="How the sentence was translated" className="mapping-report">
      <h3>How this was translated</h3>

      {!translation.rules_validated && (
        <p className="notice">
          The grammar rules in use are <strong>test-only</strong> and have <strong>not been validated by an ISL expert</strong>.
          The result is not real ISL.
        </p>
      )}

      <dl>
        <dt>Understood as</dt>
        <dd>{translation.normalized_text || "(nothing)"}</dd>

        <dt>Gloss sequence</dt>
        <dd>{translation.glosses.length > 0 ? translation.glosses.join(" ") : "(none)"}</dd>

        {translation.dropped_words.length > 0 && (
          <>
            <dt>Left out</dt>
            <dd>{list(translation.dropped_words)}</dd>
          </>
        )}

        {translation.rules_applied.length > 0 && (
          <>
            <dt>Reordered by</dt>
            <dd>{list(translation.rules_applied)}</dd>
          </>
        )}
      </dl>

      {translation.unknown_words.length > 0 && (
        <p className="panel-error">
          Not in the text dictionary: <strong>{list(translation.unknown_words)}</strong>. Each is still looked up in the
          ISL500 data by its exact name. Nothing is guessed.
        </p>
      )}
    </section>
  );
}