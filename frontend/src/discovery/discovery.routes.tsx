import React, { useState } from "react";
import DiscoveryLayout, { type DiscoveryModuleKey } from "./DiscoveryLayout";
import ClinicalTrialsView from "./modules/ClinicalTrials/ClinicalTrialsView";
import DatasetsView from "./modules/Datasets/DatasetsView";
import KnowledgeGapsView from "./modules/KnowledgeGaps/KnowledgeGapsView";
import PatentsView from "./modules/Patents/PatentsView";
import PublicationsView from "./modules/Publications/PublicationsView";
import RetractionsView from "./modules/Retractions/RetractionsView";

export interface DiscoveryRoutesProps {
  initialModule?: DiscoveryModuleKey;
  alertCount?: number;
}

export const DiscoveryRoutes: React.FC<DiscoveryRoutesProps> = ({
  initialModule = "publications",
  alertCount = 3,
}) => {
  const [activeModule, setActiveModule] = useState<DiscoveryModuleKey>(initialModule);

  const renderModule = () => {
    switch (activeModule) {
      case "publications":
        return <PublicationsView />;
      case "clinical-trials":
        return <ClinicalTrialsView />;
      case "patents":
        return <PatentsView />;
      case "datasets":
        return <DatasetsView />;
      case "knowledge-gaps":
        return <KnowledgeGapsView />;
      case "retractions":
        return <RetractionsView />;
      default:
        return <PublicationsView />;
    }
  };

  return (
    <DiscoveryLayout
      activeModule={activeModule}
      onSelectModule={setActiveModule}
      alertCount={alertCount}
    >
      {renderModule()}
    </DiscoveryLayout>
  );
};

export default DiscoveryRoutes;
