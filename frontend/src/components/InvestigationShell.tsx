"use client";

import { useState, useEffect } from "react";
import {
  InvestigationResponse,
  InvestigationReport,
  SupportingEvidenceItem,
} from "@/lib/types";
import { getInvestigation } from "@/lib/api";
import Header from "./Header";
import Sidebar from "./Sidebar";
import CommandPalette from "./CommandPalette";
import SystemOverviewModal from "./SystemOverviewModal";
import EpistemicFrameworkModal from "./EpistemicFrameworkModal";
import SourceDetailDrawer from "./SourceDetailDrawer";
import InvestigationIntake from "./InvestigationIntake";
import LiveWorkspace from "./LiveWorkspace";
import InvestigationReportView from "./InvestigationReportView";
import InvestigationHistory from "./InvestigationHistory";
import EvidenceExplorerView from "./EvidenceExplorerView";
import { AlertCircle, RefreshCw } from "lucide-react";
import { ToastProvider, useToast } from "./ToastContext";

export default function InvestigationShell() {
  const [activeView, setActiveView] = useState<
    "intake" | "workspace" | "report" | "history" | "evidence"
  >("intake");
  const [activeInvestigationId, setActiveInvestigationId] = useState<
    string | null
  >(null);
  const [activeResponse, setActiveResponse] =
    useState<InvestigationResponse | null>(null);
  const [activeReport, setActiveReport] = useState<InvestigationReport | null>(
    null
  );
  const [loadingReport, setLoadingReport] = useState(false);
  const [reportError, setReportError] = useState<string | null>(null);

  // Initialize from URL query parameters on initial mount if present
  useEffect(() => {
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      const viewParam = params.get("view");
      const idParam = params.get("id");

      if (idParam) {
        handleSelectInvestigation(idParam);
      } else if (
        viewParam &&
        ["intake", "workspace", "report", "history", "evidence"].includes(viewParam)
      ) {
        setActiveView(viewParam as any);
      }
    }
  }, []);

  // Modals & Drawers state
  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false);
  const [systemOverviewOpen, setSystemOverviewOpen] = useState(false);
  const [epistemicFrameworkOpen, setEpistemicFrameworkOpen] = useState(false);
  const [inspectDrawerEvidence, setInspectDrawerEvidence] = useState<SupportingEvidenceItem | null>(null);
  const [inspectDrawerOpen, setInspectDrawerOpen] = useState(false);

  // When a new investigation is launched from intake
  const handleInvestigationStarted = (response: InvestigationResponse) => {
    setActiveInvestigationId(response.investigation_id);
    setActiveResponse(response);

    if (response.status === "COMPLETED" && response.report) {
      setActiveReport(response.report);
      setActiveView("report");
    } else {
      setActiveView("workspace");
    }
  };

  // When user opens a specific investigation from archive or workspace
  const handleSelectInvestigation = async (investigationId: string) => {
    setActiveInvestigationId(investigationId);
    setLoadingReport(true);
    setReportError(null);

    try {
      const inv = await getInvestigation(investigationId);
      setActiveResponse(inv);
      if (inv.report) {
        setActiveReport(inv.report);
        setActiveView("report");
      } else {
        setActiveView("workspace");
      }
    } catch (err: any) {
      setReportError(err.message || "Failed to load investigation details");
      setActiveView("workspace");
    } finally {
      setLoadingReport(false);
    }
  };

  const handleInspectEvidence = (item: SupportingEvidenceItem) => {
    setInspectDrawerEvidence(item);
    setInspectDrawerOpen(true);
  };

  // Active investigation title for breadcrumb
  const activeTitle =
    activeResponse?.plan?.inquiry ||
    activeResponse?.query ||
    (activeInvestigationId ? `Case ${activeInvestigationId.slice(0, 8)}` : null);

  return (
    <ToastProvider>
      <div className="min-h-screen flex bg-[#07090e] text-ivory-100 selection:bg-signal-600 selection:text-white">
        {/* Left Sidebar */}
        <Sidebar
          activeView={activeView}
          onSelectView={setActiveView}
          activeInvestigationId={activeInvestigationId}
          hasActiveReport={!!activeReport}
          onOpenSystemOverview={() => setSystemOverviewOpen(true)}
          onOpenEpistemicFramework={() => setEpistemicFrameworkOpen(true)}
        />

        {/* Main Content Area with Header */}
        <div className="flex-1 flex flex-col min-w-0 overflow-y-auto">
          {/* Top Command Bar & Breadcrumbs */}
          <Header
            activeView={activeView}
            onSelectView={setActiveView}
            activeInvestigationId={activeInvestigationId}
            activeInvestigationTitle={activeTitle}
            onOpenCommandPalette={() => setCommandPaletteOpen(true)}
            onOpenSystemOverview={() => setSystemOverviewOpen(true)}
          />

          {/* Main View Container */}
          <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-10">
            {loadingReport && (
              <div className="bg-[#090d16] border border-editorial-border rounded p-8 text-center text-ivory-400 font-mono text-xs mb-6">
                <RefreshCw className="w-5 h-5 animate-spin mx-auto text-signal-500 mb-2" />
                <span>Retrieving complete investigation dossier from MongoDB...</span>
              </div>
            )}

            {reportError && (
              <div className="bg-rose-950/40 border border-rose-900/60 rounded p-4 text-xs font-mono text-rose-300 flex items-center space-x-2 mb-6">
                <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
                <span>{reportError}</span>
              </div>
            )}

            {/* View 1: New Inquiry Intake & Landing */}
            {activeView === "intake" && (
              <InvestigationIntake
                onInvestigationStarted={handleInvestigationStarted}
                onExploreArchive={() => setActiveView("history")}
              />
            )}

            {/* View 2: Live SSE Workspace */}
            {activeView === "workspace" && activeInvestigationId && (
              <LiveWorkspace
                investigationId={activeInvestigationId}
                initialData={activeResponse}
                onViewReport={handleSelectInvestigation}
              />
            )}

            {/* View 3: Complete 12-Section Report Dossier */}
            {activeView === "report" && activeReport && (
              <InvestigationReportView
                report={activeReport}
                onBackToIntake={() => setActiveView("intake")}
              />
            )}

            {/* View 4: Archive History */}
            {activeView === "history" && (
              <InvestigationHistory
                onSelectInvestigation={handleSelectInvestigation}
                onNewInquiry={() => setActiveView("intake")}
              />
            )}

            {/* View 5: Evidence Vault & Explorer */}
            {activeView === "evidence" && (
              <EvidenceExplorerView
                onInspectEvidence={handleInspectEvidence}
                onSelectInvestigation={handleSelectInvestigation}
              />
            )}
          </main>

          {/* Editorial Footer */}
          <footer className="border-t border-editorial-border py-8 text-center text-xs font-mono text-ivory-500 bg-[#06080d]">
            <div className="max-w-7xl mx-auto px-4 flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center space-x-2">
                <span className="font-serif font-bold text-ivory-300">CIVIC BLACK BOX</span>
                <span>&mdash;</span>
                <span>Autonomous AI Forensic Investigation Engine</span>
              </div>

              <div className="text-[11px] text-ivory-600">
                Strict Epistemic Attribution Standard · Genuine Public Data Only
              </div>
            </div>
          </footer>
        </div>

        {/* Global Command Palette (Ctrl+K) */}
        <CommandPalette
          isOpen={commandPaletteOpen}
          onClose={() => setCommandPaletteOpen(false)}
          onSelectView={setActiveView}
          onSelectInvestigation={handleSelectInvestigation}
          onOpenSystemOverview={() => setSystemOverviewOpen(true)}
          onOpenEpistemicFramework={() => setEpistemicFrameworkOpen(true)}
        />

        {/* Global System Overview Modal */}
        <SystemOverviewModal
          isOpen={systemOverviewOpen}
          onClose={() => setSystemOverviewOpen(false)}
        />

        {/* Global Epistemic Framework Modal */}
        <EpistemicFrameworkModal
          isOpen={epistemicFrameworkOpen}
          onClose={() => setEpistemicFrameworkOpen(false)}
        />

        {/* Global Evidence Drawer (for Evidence Explorer) */}
        <SourceDetailDrawer
          evidence={inspectDrawerEvidence}
          isOpen={inspectDrawerOpen}
          onClose={() => setInspectDrawerOpen(false)}
        />
      </div>
    </ToastProvider>
  );
}
