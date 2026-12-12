import { BrowserRouter, NavLink, Navigate, Route, Routes } from "react-router-dom";

function WorkspaceSection({ title, description }: { title: string; description: string }) {
  return (
    <section className="panel">
      <h2>{title}</h2>
      <p>{description}</p>
    </section>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <div className="layout">
        <header className="topbar">
          <h1>Immune Regulatory Atlas</h1>
          <nav className="nav">
            <NavLink to="/context">Context Builder</NavLink>
            <NavLink to="/upload">Data Upload</NavLink>
            <NavLink to="/engine">Hypothesis Engine</NavLink>
            <NavLink to="/evidence">Evidence Explorer</NavLink>
            <NavLink to="/conflicts">Conflict Explorer</NavLink>
          </nav>
        </header>
        <main className="main">
          <Routes>
            <Route path="/" element={<Navigate to="/context" replace />} />
            <Route
              path="/context"
              element={
                <WorkspaceSection
                  title="Context Builder"
                  description="Configure organism, cell type, oxygen state, and inference mode."
                />
              }
            />
            <Route
              path="/upload"
              element={
                <WorkspaceSection
                  title="Data Upload"
                  description="Upload and validate axis measurement datasets."
                />
              }
            />
            <Route
              path="/engine"
              element={
                <WorkspaceSection
                  title="Hypothesis Engine"
                  description="Run 16-axis hypothesis evaluation and inspect axis confidence states."
                />
              }
            />
            <Route
              path="/evidence"
              element={
                <WorkspaceSection
                  title="Evidence Explorer"
                  description="Inspect rule provenance, supporting evidence, and NOT_MEASURED items."
                />
              }
            />
            <Route
              path="/conflicts"
              element={
                <WorkspaceSection
                  title="Conflict Explorer"
                  description="Review cross-axis conflicts and guardrail triggers."
                />
              }
            />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}
