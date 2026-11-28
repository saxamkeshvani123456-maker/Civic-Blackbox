"use client";

import React, { useState, useEffect, useRef } from "react";
import { InvestigationResponse } from "@/lib/types";
import { listInvestigations } from "@/lib/api";
import {
  Search,
  PlusCircle,
  Archive,
  FileText,
  Activity,
  Layers,
  Database,
  BookOpen,
  ArrowRight,
  ShieldCheck,
  Compass,
  Command,
  X,
  Sparkles,
} from "lucide-react";

interface CommandPaletteProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectView: (view: "intake" | "workspace" | "history" | "report" | "evidence") => void;
  onSelectInvestigation: (investigationId: string) => void;
  onOpenSystemOverview: () => void;
  onOpenEpistemicFramework: () => void;
}

interface ActionItem {
  id: string;
  category: "NAVIGATION" | "CASE_ARCHIVE" | "BLUEPRINT" | "SYSTEM";
  title: string;
  subtitle: string;
  icon: React.ComponentType<{ className?: string }>;
  action: () => void;
  badge?: string;
}

export default function CommandPalette({
  isOpen,
  onClose,
  onSelectView,
  onSelectInvestigation,
  onOpenSystemOverview,
  onOpenEpistemicFramework,
}: CommandPaletteProps) {
  const [query, setQuery] = useState("");
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [investigations, setInvestigations] = useState<InvestigationResponse[]>([]);
  const inputRef = useRef<HTMLInputElement>(null);

  // Fetch investigations when opened
  useEffect(() => {
    if (isOpen) {
      listInvestigations(15)
        .then((items) => setInvestigations(items || []))
        .catch(() => {});
      setTimeout(() => inputRef.current?.focus(), 50);
    } else {
      setQuery("");
      setSelectedIndex(0);
    }
  }, [isOpen]);

  // Global Ctrl+K / Cmd+K listener
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (isOpen) {
          onClose();
        } else {
          // Trigger open via parent or dispatch
        }
      }
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  // Build command list
  const baseActions: ActionItem[] = [
    {
      id: "nav-new",
      category: "NAVIGATION",
      title: "Start New Civic Investigation",
      subtitle: "Open autonomous evidence intake console",
      icon: PlusCircle,
      action: () => {
        onSelectView("intake");
        onClose();
      },
      badge: "Inquiry",
    },
    {
      id: "nav-archive",
      category: "NAVIGATION",
      title: "Open Investigation Archive",
      subtitle: "Browse all persisted cases and empirical dossiers in MongoDB",
      icon: Archive,
      action: () => {
        onSelectView("history");
        onClose();
      },
      badge: "Archive",
    },
    {
      id: "nav-evidence",
      category: "NAVIGATION",
      title: "Open Evidence Vault & Explorer",
      subtitle: "Search canonical extracted public records across sources",
      icon: Database,
      action: () => {
        onSelectView("evidence");
        onClose();
      },
      badge: "Evidence",
    },
    {
      id: "sys-telemetry",
      category: "SYSTEM",
      title: "System Telemetry & Health Audit",
      subtitle: "Inspect live MongoDB, Qdrant 768-dim vectors, and Gemini status",
      icon: Activity,
      action: () => {
        onOpenSystemOverview();
        onClose();
      },
      badge: "Telemetry",
    },
    {
      id: "sys-epistemic",
      category: "SYSTEM",
      title: "Forensic Methodology & Epistemic Standards",
      subtitle: "Review mathematical rules for discharge, reanalysis, and non-fabrication",
      icon: BookOpen,
      action: () => {
        onOpenEpistemicFramework();
        onClose();
      },
      badge: "Standards",
    },
  ];

  // Convert loaded investigations to action items
  const investigationActions: ActionItem[] = investigations.map((inv) => ({
    id: `inv-${inv.investigation_id}`,
    category: "CASE_ARCHIVE",
    title: inv.plan?.inquiry || `Investigation ${inv.investigation_id.slice(0, 14)}`,
    subtitle: `ID: ${inv.investigation_id} · ${inv.plan?.location_name || "Location resolved"} · ${inv.status}`,
    icon: FileText,
    action: () => {
      onSelectInvestigation(inv.investigation_id);
      onClose();
    },
    badge: inv.report?.coverage_status || inv.status,
  }));

  const allActions = [...baseActions, ...investigationActions];

  const filteredActions = query.trim()
    ? allActions.filter(
        (a) =>
          a.title.toLowerCase().includes(query.toLowerCase()) ||
          a.subtitle.toLowerCase().includes(query.toLowerCase()) ||
          a.id.toLowerCase().includes(query.toLowerCase())
      )
    : allActions;

  // Arrow key navigation
  useEffect(() => {
    const handleNavigation = (e: KeyboardEvent) => {
      if (!isOpen) return;
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setSelectedIndex((prev) => (prev + 1) % (filteredActions.length || 1));
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        setSelectedIndex((prev) => (prev - 1 + filteredActions.length) % (filteredActions.length || 1));
      } else if (e.key === "Enter") {
        e.preventDefault();
        if (filteredActions[selectedIndex]) {
          filteredActions[selectedIndex].action();
        }
      }
    };
    window.addEventListener("keydown", handleNavigation);
    return () => window.removeEventListener("keydown", handleNavigation);
  }, [isOpen, filteredActions, selectedIndex]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto p-4 sm:p-6 md:p-20 flex items-start justify-center">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black/70 backdrop-blur-sm transition-opacity"
        onClick={onClose}
      />

      {/* Palette Dialog */}
      <div className="relative bg-[#090d16] border border-editorial-border w-full max-w-2xl rounded-lg shadow-2xl overflow-hidden text-ivory-100 flex flex-col max-h-[80vh] z-10">
        {/* Search Input Bar */}
        <div className="p-4 border-b border-editorial-border flex items-center space-x-3 bg-[#0d121f]">
          <Search className="w-5 h-5 text-signal-500 shrink-0" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setSelectedIndex(0);
            }}
            placeholder="Type a command, query, or investigation ID..."
            className="flex-1 bg-transparent border-0 outline-none text-sm text-ivory-100 placeholder:text-ivory-400 font-sans"
          />
          <div className="flex items-center space-x-1.5 font-mono text-[10px] text-ivory-400 bg-[#141b2c] border border-white/5 px-2 py-0.5 rounded">
            <span>ESC</span>
          </div>
        </div>

        {/* Results List */}
        <div className="flex-1 overflow-y-auto p-2 divide-y divide-white/5">
          {filteredActions.length === 0 ? (
            <div className="p-8 text-center text-xs font-mono text-ivory-400">
              No matching commands or investigation records found for &quot;{query}&quot;.
            </div>
          ) : (
            filteredActions.map((action, idx) => {
              const Icon = action.icon;
              const isSelected = idx === selectedIndex;
              return (
                <div
                  key={action.id}
                  onClick={action.action}
                  onMouseEnter={() => setSelectedIndex(idx)}
                  className={`p-3 rounded-md cursor-pointer transition-all flex items-center justify-between ${
                    isSelected
                      ? "bg-editorial-card border border-signal-600/40 text-ivory-50"
                      : "hover:bg-editorial-surface text-ivory-300"
                  }`}
                >
                  <div className="flex items-center space-x-3 min-w-0 pr-4">
                    <div
                      className={`w-7 h-7 rounded flex items-center justify-center shrink-0 ${
                        isSelected
                          ? "bg-signal-950/80 border border-signal-600 text-signal-400"
                          : "bg-[#111726] border border-white/5 text-ivory-400"
                      }`}
                    >
                      <Icon className="w-3.5 h-3.5" />
                    </div>
                    <div className="min-w-0">
                      <div className="flex items-center space-x-2">
                        <span className="font-serif text-sm font-semibold truncate">
                          {action.title}
                        </span>
                        {action.badge && (
                          <span className="text-[9px] font-mono px-1.5 py-0.2 rounded bg-[#162035] text-signal-400 border border-signal-800/50">
                            {action.badge}
                          </span>
                        )}
                      </div>
                      <p className="text-[11px] text-ivory-400 font-mono truncate">
                        {action.subtitle}
                      </p>
                    </div>
                  </div>

                  <ArrowRight
                    className={`w-4 h-4 shrink-0 transition-transform ${
                      isSelected ? "text-signal-400 translate-x-1" : "text-ivory-400"
                    }`}
                  />
                </div>
              );
            })
          )}
        </div>

        {/* Footer shortcuts */}
        <div className="p-3 bg-[#080c14] border-t border-editorial-border flex items-center justify-between text-[11px] font-mono text-ivory-400">
          <div className="flex items-center space-x-3">
            <span>
              <kbd className="bg-[#121828] border border-white/10 px-1 py-0.5 rounded text-[10px]">
                ↑
              </kbd>{" "}
              <kbd className="bg-[#121828] border border-white/10 px-1 py-0.5 rounded text-[10px]">
                ↓
              </kbd>{" "}
              to navigate
            </span>
            <span>
              <kbd className="bg-[#121828] border border-white/10 px-1 py-0.5 rounded text-[10px]">
                ↵
              </kbd>{" "}
              to select
            </span>
          </div>
          <span className="text-signal-400 font-serif italic text-xs">
            CIVIC BLACK BOX
          </span>
        </div>
      </div>
    </div>
  );
}
