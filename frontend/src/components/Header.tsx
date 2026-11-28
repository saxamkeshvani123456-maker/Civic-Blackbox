"use client";

import React, { useState } from "react";
import HealthStatusBadge from "./HealthStatusBadge";
import {
  Search,
  PlusCircle,
  Menu,
  X,
  FileText,
  ChevronRight,
  Command,
  Activity,
  Layers,
  Sparkles,
} from "lucide-react";

interface HeaderProps {
  activeView: "intake" | "workspace" | "history" | "report" | "evidence";
  onSelectView: (view: "intake" | "workspace" | "history" | "report" | "evidence") => void;
  activeInvestigationId?: string | null;
  activeInvestigationTitle?: string | null;
  onOpenCommandPalette: () => void;
  onOpenSystemOverview: () => void;
}

export default function Header({
  activeView,
  onSelectView,
  activeInvestigationId,
  activeInvestigationTitle,
  onOpenCommandPalette,
  onOpenSystemOverview,
}: HeaderProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Friendly title mapping
  const viewTitles: Record<string, string> = {
    intake: "New Inquiry",
    workspace: "Live Workspace",
    history: "Case Archive",
    report: "Investigation Dossier",
    evidence: "Evidence Vault",
  };

  return (
    <header className="border-b border-editorial-border bg-[#080b13]/95 backdrop-blur-md sticky top-0 z-40 h-16 flex items-center px-4 sm:px-6 justify-between">
      {/* Left: Breadcrumbs & Current Investigation Context */}
      <div className="flex items-center space-x-2 text-xs font-mono min-w-0 pr-4">
        <div>
          <button
            onClick={() => onSelectView("intake")}
            className="text-ivory-400 hover:text-ivory-100 transition-colors cursor-pointer shrink-0 font-serif font-bold text-sm tracking-wide text-ivory-200 block"
          >
            CIVIC BLACK BOX
          </button>
          <span className="sr-only">Every Incident Leaves Evidence.</span>
        </div>

        <ChevronRight className="w-3.5 h-3.5 text-ivory-500 shrink-0" />

        <button
          onClick={() => onSelectView(activeView)}
          className="text-signal-400 hover:text-signal-300 font-semibold transition-colors cursor-pointer shrink-0"
        >
          {viewTitles[activeView] || "Console"}
        </button>

        {activeInvestigationId && (
          <>
            <ChevronRight className="w-3.5 h-3.5 text-ivory-500 shrink-0 hidden sm:inline" />
            <div className="hidden sm:flex items-center space-x-1.5 min-w-0">
              <span className="text-[10px] text-ivory-400 bg-[#121828] border border-white/5 px-2 py-0.5 rounded font-mono shrink-0">
                {activeInvestigationId.slice(0, 12)}
              </span>
              {activeInvestigationTitle && (
                <span className="text-xs text-ivory-300 truncate max-w-xs font-sans">
                  &ldquo;{activeInvestigationTitle}&rdquo;
                </span>
              )}
            </div>
          </>
        )}
      </div>

      {/* Right Controls: Command Palette Search, Health Badge, New Inquiry Shortcut */}
      <div className="flex items-center space-x-2.5 sm:space-x-3">
        {/* Global Search / Command Palette Launcher */}
        <button
          onClick={onOpenCommandPalette}
          className="flex items-center space-x-2 bg-[#0d121f] hover:bg-[#121929] border border-editorial-border hover:border-signal-600/50 rounded-md px-3 py-1.5 text-xs text-ivory-400 transition-all cursor-pointer group shadow-sm"
          title="Search investigations, commands, and blueprints (Ctrl+K)"
        >
          <Search className="w-3.5 h-3.5 text-signal-400 group-hover:text-signal-300" />
          <span className="hidden md:inline font-sans text-ivory-300">Quick search...</span>
          <kbd className="hidden sm:inline-flex items-center space-x-0.5 font-mono text-[10px] bg-[#162035] border border-white/10 px-1.5 py-0.5 rounded text-ivory-400">
            <span>⌘K</span>
          </kbd>
        </button>

        {/* System Health Telemetry Badge */}
        <div className="hidden sm:block">
          <HealthStatusBadge onOpenDetails={onOpenSystemOverview} />
        </div>

        {/* Primary "+ New Inquiry" Button */}
        <button
          onClick={() => onSelectView("intake")}
          className="flex items-center space-x-1.5 bg-signal-600 hover:bg-signal-500 text-white px-3 py-1.5 rounded-md text-xs font-mono font-semibold transition-all cursor-pointer shadow-sm shadow-signal-900/40"
          title="Start a new empirical investigation"
        >
          <PlusCircle className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">NEW INQUIRY</span>
        </button>

        {/* Mobile Drawer Toggle */}
        <button
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          className="md:hidden p-1.5 rounded bg-editorial-card border border-editorial-border text-ivory-300 hover:text-white"
        >
          {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>
      </div>

      {/* Mobile Drawer Menu */}
      {mobileMenuOpen && (
        <div className="absolute top-16 left-0 w-full bg-[#070a11] border-b border-editorial-border p-4 shadow-2xl md:hidden flex flex-col space-y-2 z-50 font-mono text-xs">
          <button
            onClick={() => {
              onSelectView("intake");
              setMobileMenuOpen(false);
            }}
            className={`p-2.5 rounded text-left flex items-center space-x-2 ${
              activeView === "intake" ? "bg-editorial-card text-signal-400 font-bold" : "text-ivory-300"
            }`}
          >
            <PlusCircle className="w-4 h-4" />
            <span>New Investigation</span>
          </button>

          <button
            onClick={() => {
              onSelectView("history");
              setMobileMenuOpen(false);
            }}
            className={`p-2.5 rounded text-left flex items-center space-x-2 ${
              activeView === "history" ? "bg-editorial-card text-signal-400 font-bold" : "text-ivory-300"
            }`}
          >
            <Layers className="w-4 h-4" />
            <span>Investigation Archive</span>
          </button>

          {activeInvestigationId && (
            <button
              onClick={() => {
                onSelectView("workspace");
                setMobileMenuOpen(false);
              }}
              className={`p-2.5 rounded text-left flex items-center space-x-2 ${
                activeView === "workspace" ? "bg-editorial-card text-signal-400 font-bold" : "text-ivory-300"
              }`}
            >
              <Activity className="w-4 h-4 text-signal-400" />
              <span>Live Workspace ({activeInvestigationId.slice(0, 8)})</span>
            </button>
          )}

          <button
            onClick={() => {
              onSelectView("evidence");
              setMobileMenuOpen(false);
            }}
            className={`p-2.5 rounded text-left flex items-center space-x-2 ${
              activeView === "evidence" ? "bg-editorial-card text-signal-400 font-bold" : "text-ivory-300"
            }`}
          >
            <FileText className="w-4 h-4" />
            <span>Evidence Vault</span>
          </button>

          <button
            onClick={() => {
              onOpenSystemOverview();
              setMobileMenuOpen(false);
            }}
            className="p-2.5 rounded text-left flex items-center space-x-2 text-ivory-400 hover:text-ivory-100"
          >
            <Activity className="w-4 h-4 text-emerald-400" />
            <span>System Telemetry</span>
          </button>
        </div>
      )}
    </header>
  );
}
