import React, { useCallback, useEffect, useState } from "react";
import type { BookmarkToggleResponse, GlossaryResponse, GlossaryTerm } from "./types";

export interface GlossaryProps {
  learnerId?: string;
  apiBase?: string;
}

export const Glossary: React.FC<GlossaryProps> = ({
  learnerId = "default-learner",
  apiBase = "/api/v1/learning",
}) => {
  const [query, setQuery] = useState<string>("");
  const [terms, setTerms] = useState<GlossaryTerm[]>([]);
  const [bookmarks, setBookmarks] = useState<Record<string, boolean>>({});
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadTerms = useCallback(
    async (searchText: string) => {
      setErrorMsg(null);
      try {
        const suffix = searchText.trim()
          ? `?q=${encodeURIComponent(searchText.trim())}`
          : "";
        const res = await fetch(`${apiBase}/glossary${suffix}`);
        if (!res.ok) {
          throw new Error(`GET /glossary failed (${res.status})`);
        }
        const data = (await res.json()) as GlossaryResponse;
        setTerms(data.terms ?? []);
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : "Failed to load glossary");
      }
    },
    [apiBase]
  );

  useEffect(() => {
    void loadTerms(query);
  }, [loadTerms, query]);

  const handleToggleBookmark = async (term: string) => {
    const entityId = term.toLowerCase().replace(/\s+/g, "_");
    setErrorMsg(null);
    try {
      const res = await fetch(`${apiBase}/bookmarks/toggle`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          learner_id: learnerId,
          entity_type: "glossary_term",
          entity_id: entityId,
        }),
      });
      if (!res.ok) {
        throw new Error(`POST /bookmarks/toggle failed (${res.status})`);
      }
      const data = (await res.json()) as BookmarkToggleResponse;
      setBookmarks((prev) => ({ ...prev, [entityId]: data.bookmarked }));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to toggle bookmark");
    }
  };

  return (
    <section className="lr-glossary" aria-label="Glossary">
      <header className="lr-toolbar">
        <div>
          <h2>Phase 4 Glossary</h2>
          <p className="lr-subtitle">
            Definitions, cross-module links, and persisted learner bookmarks.
          </p>
        </div>
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search terms or definitions"
          aria-label="Search glossary"
        />
      </header>

      {errorMsg && (
        <div className="lr-alert" role="alert">
          {errorMsg}
        </div>
      )}

      <dl className="lr-glossary-list">
        {terms.map((item) => {
          const entityId = item.term.toLowerCase().replace(/\s+/g, "_");
          const isBookmarked = Boolean(bookmarks[entityId]);
          return (
            <div key={item.term} className="lr-card lr-glossary-item">
              <div className="lr-card-header">
                <dt>{item.term}</dt>
                <button
                  type="button"
                  aria-pressed={isBookmarked}
                  onClick={() => void handleToggleBookmark(item.term)}
                >
                  {isBookmarked ? "Bookmarked" : "Bookmark"}
                </button>
              </div>
              <dd>{item.definition}</dd>
            </div>
          );
        })}
      </dl>
    </section>
  );
};
