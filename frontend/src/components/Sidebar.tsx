"use client";

import React, { useState, useEffect } from "react";
import {
  Crosshair,
  PlusCircle,
  Archive,
  FileText,
  Activity,
  Database,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  ShieldCheck,
  Compass,
  Cpu,
  Layers,
} from "lucide-react";

interface SidebarProps {
  activeView: "intake" | "workspace" | "history" | "report" | "evidence";
  onSelectView: (view: "intake" | "workspace" | "history" | "report" | "evidence") => void;
  activeInvestigationId?: string | null;
  hasActiveReport: boolean;
  onOpenSystemOverview: () => void;
  onOpenEpistemicFramework: () => void;
}

export default function Sidebar({
  activeView,
  onSelectView,
  activeInvestigationId,
  hasActiveReport,
  onOpenSystemOverview,
  onOpenEpistemicFramework,
}: SidebarProps) {
  const [isCollapsed, setIsCollapsed] = useState(false);

  useEffect(() => {
    if (typeof window !== "undefined" && window.innerWidth < 1024) {
      setIsCollapsed(true);
    }
  }, []);

  const navItems = [
    {
      id: "intake" as const,
      label: "New Investigation",
      shortLabel: "New",
      icon: PlusCircle,
      description: "Launch evidence inquiry",
    },
    {
      id: "history" as const,
      label: "Investigation Archive",
      shortLabel: "Archive",
      icon: Archive,
      description: "Persisted MongoDB cases",
    },
    ...(activeInvestigationId
      ? [
          {
            id: "workspace" as const,
            label: "Live Workspace",
            shortLabel: "Live",
            icon: Cpu,
            description: `Active Run (${activeInvestigationId.slice(0, 8)})`,
            badge: "Active",
          },
        ]
      : []),
    ...(hasActiveReport
      ? [
          {
            id: "report" as const,
            label: "Dossier Report",
            shortLabel: "Dossier",
            icon: FileText,
            description: "12-section investigation",
          },
        ]
      : []),
    {
      id: "evidence" as const,
      label: "Evidence Vault",
      shortLabel: "Vault",
      icon: Database,
      description: "Extracted public records",
    },
  ];

  return (
    <aside
      className={`border-r border-editorial-border bg-[#070a11] hidden md:flex flex-col justify-between transition-all duration-300 z-30 shrink-0 ${
        isCollapsed ? "w-16" : "w-64"
      }`}
    >
      {/* Top Brand Logo Section */}
      <div>
        <div
          onClick={() => onSelectView("intake")}
          className={`h-16 border-b border-editorial-border flex items-center cursor-pointer group transition-colors hover:bg-editorial-surface/40 ${
            isCollapsed ? "justify-center px-2" : "px-5 space-x-3"
          }`}
          title="Civic Black Box — Home"
        >
          <div className="w-9 h-9 rounded bg-[#101625] border border-signal-600/60 flex items-center justify-center shrink-0 shadow-sm group-hover:border-signal-500 transition-colors">
            <Crosshair className="w-4 h-4 text-signal-500 group-hover:rotate-45 transition-transform duration-300" />
          </div>

          {!isCollapsed && (
            <div className="min-w-0 flex-1">
              <div className="flex items-center space-x-1.5">
                <span className="font-serif font-bold text-sm tracking-wide text-ivory-50 truncate">
                  CIVIC BLACK BOX
                </span>
              </div>
              <p className="text-[10px] text-ivory-500 font-serif italic truncate">
                Every Incident Leaves Evidence.
              </p>
            </div>
          )}
        </div>

        {/* Primary Navigation Items */}
        <div className="p-3 space-y-1">
          <div className="px-2 py-1 mb-1">
            {!isCollapsed ? (
              <span className="text-[9px] font-mono uppercase tracking-widest text-ivory-500 font-semibold">
                INVESTIGATION CONSOLE
              </span>
            ) : (
              <div className="w-4 h-0.5 bg-editorial-border mx-auto" />
            )}
          </div>

          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeView === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onSelectView(item.id)}
                className={`w-full flex items-center rounded-md transition-all text-left cursor-pointer group relative ${
                  isCollapsed ? "justify-center p-2.5" : "px-3 py-2 space-x-3"
                } ${
                  isActive
                    ? "bg-[#111726] border border-signal-600/50 text-ivory-50 shadow-sm"
                    : "text-ivory-400 hover:text-ivory-100 hover:bg-editorial-surface/60"
                }`}
                title={isCollapsed ? `${item.label} — ${item.description}` : undefined}
              >
                {/* Active Accent Bar */}
                {isActive && (
                  <div className="absolute left-0 top-1/2 -translate-y-1/2 w-1 h-5 bg-signal-500 rounded-r" />
                )}

                <Icon
                  className={`w-4 h-4 shrink-0 transition-colors ${
                    isActive ? "text-signal-400" : "text-ivory-400 group-hover:text-ivory-200"
                  }`}
                />

                {!isCollapsed && (
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-mono font-medium truncate">
                        {item.label}
                      </span>
                      {item.badge && (
                        <span className="text-[8px] font-mono uppercase px-1 py-0.2 rounded bg-signal-950 border border-signal-700 text-signal-400 font-bold animate-pulse">
                          {item.badge}
                        </span>
                      )}
                    </div>
                    <span className="text-[10px] text-ivory-500 font-sans truncate block">
                      {item.description}
                    </span>
                  </div>
                )}
              </button>
            );
          })}
        </div>

        {/* System & Epistemic Sections */}
        <div className="p-3 border-t border-white/5 space-y-1">
          <div className="px-2 py-1 mb-1">
            {!isCollapsed ? (
              <span className="text-[9px] font-mono uppercase tracking-widest text-ivory-500 font-semibold">
                SYSTEM & STANDARDS
              </span>
            ) : (
              <div className="w-4 h-0.5 bg-editorial-border mx-auto" />
            )}
          </div>

          {/* System Telemetry */}
          <button
            onClick={onOpenSystemOverview}
            className={`w-full flex items-center rounded-md transition-all text-left cursor-pointer group ${
              isCollapsed ? "justify-center p-2.5" : "px-3 py-2 space-x-3"
            } text-ivory-400 hover:text-ivory-100 hover:bg-editorial-surface/60`}
            title={isCollapsed ? "System Telemetry & Health Audit" : undefined}
          >
            <Activity className="w-4 h-4 text-emerald-400 shrink-0" />
            {!isCollapsed && (
              <div className="min-w-0 flex-1">
                <span className="text-xs font-mono font-medium block truncate">
                  System Telemetry
                </span>
                <span className="text-[10px] text-ivory-500 font-sans block truncate">
                  MongoDB · Qdrant · Gemini
                </span>
              </div>
            )}
          </button>

          {/* Epistemic Framework */}
          <button
            onClick={onOpenEpistemicFramework}
            className={`w-full flex items-center rounded-md transition-all text-left cursor-pointer group ${
              isCollapsed ? "justify-center p-2.5" : "px-3 py-2 space-x-3"
            } text-ivory-400 hover:text-ivory-100 hover:bg-editorial-surface/60`}
            title={isCollapsed ? "Forensic Methodology & Standards" : undefined}
          >
            <BookOpen className="w-4 h-4 text-signal-400 shrink-0" />
            {!isCollapsed && (
              <div className="min-w-0 flex-1">
                <span className="text-xs font-mono font-medium block truncate">
                  Epistemic Framework
                </span>
                <span className="text-[10px] text-ivory-500 font-sans block truncate">
                  Methodology & Separation
                </span>
              </div>
            )}
          </button>
        </div>
      </div>

      {/* Collapse / Expand Toggle at Bottom */}
      <div className="p-3 border-t border-editorial-border bg-[#05080e] flex items-center justify-between">
        {!isCollapsed && (
          <div className="min-w-0 flex-1 pl-1">
            <span className="text-[10px] font-mono text-ivory-500 block truncate">
              CIVIC BLACK BOX
            </span>
            <span className="text-[9px] font-mono text-emerald-400 flex items-center space-x-1">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 inline-block animate-pulse" />
              <span>DAEMON ONLINE</span>
            </span>
          </div>
        )}

        <button
          onClick={() => setIsCollapsed(!isCollapsed)}
          className="p-1.5 rounded hover:bg-editorial-surface text-ivory-400 hover:text-ivory-100 transition-colors cursor-pointer shrink-0 mx-auto"
          title={isCollapsed ? "Expand Sidebar" : "Collapse Sidebar"}
        >
          {isCollapsed ? (
            <ChevronRight className="w-4 h-4" />
          ) : (
            <ChevronLeft className="w-4 h-4" />
          )}
        </button>
      </div>
    </aside>
  );
}
