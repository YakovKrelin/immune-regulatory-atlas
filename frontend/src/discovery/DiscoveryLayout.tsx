import React from "react";
import "./discovery.tokens.css";

export type DiscoveryModuleKey =
  | "publications"
  | "clinical-trials"
  | "patents"
  | "datasets"
  | "knowledge-gaps"
  | "retractions";

export interface DiscoveryNavItem {
  key: DiscoveryModuleKey;
  label: string;
  providers: string[];
  day: number;
}

export const DISCOVERY_MODULES: DiscoveryNavItem[] = [
  { key: "publications", label: "Publications", providers: ["PubMed", "Europe PMC", "bioRxiv"], day: 112 },
  { key: "clinical-trials", label: "Clinical Trials", providers: ["ClinicalTrials.gov", "EU CTR", "WHO ICTRP"], day: 113 },
  { key: "patents", label: "Patents", providers: ["USPTO", "EPO", "WIPO"], day: 114 },
  { key: "datasets", label: "Datasets", providers: ["GEO", "SRA", "ImmPort"], day: 115 },
  { key: "knowledge-gaps", label: "Knowledge Gaps", providers: ["Axis Coverage", "Gap Matrix"], day: 116 },
  { key: "retractions", label: "Retractions", providers: ["Retractions", "Corrections", "Updates"], day: 117 },
];

export interface DiscoveryLayoutProps {
  activeModule: DiscoveryModuleKey;
  onSelectModule: (moduleKey: DiscoveryModuleKey) => void;
  alertCount?: number;
  children: React.ReactNode;
}

export const DiscoveryLayout: React.FC<DiscoveryLayoutProps> = ({
  activeModule,
  onSelectModule,
  alertCount = 0,
  children,
}) => {
  return (
    <div className="discovery-shell" data-phase="5" data-active-module={activeModule}>
      <aside className="discovery-sidebar" aria-label="Discovery Layer Navigation">
        <header className="discovery-header">
          <span className="discovery-kicker">Phase 5 · Days 111–120</span>
          <h2>Discovery Layer</h2>
        </header>
        <nav className="discovery-nav">
          {DISCOVERY_MODULES.map((item) => {
            const isActive = item.key === activeModule;
            return (
              <button
                key={item.key}
                type="button"
                className={isActive ? "discovery-nav-item is-active" : "discovery-nav-item"}
                onClick={() => onSelectModule(item.key)}
              >
                <span>{item.label}</span>
                {item.key === "retractions" && alertCount > 0 ? (
                  <span className="discovery-badge">{alertCount}</span>
                ) : null}
              </button>
            );
          })}
        </nav>
      </aside>
      <main className="discovery-main">{children}</main>
    </div>
  );
};

export default DiscoveryLayout;
