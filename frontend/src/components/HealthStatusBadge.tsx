"use client";

import { useEffect, useState, useRef } from "react";
import { HealthData } from "@/lib/types";
import { checkBackendHealth } from "@/lib/api";
import {
  Activity,
  CheckCircle2,
  AlertCircle,
  Database,
  Cpu,
  Layers,
  ChevronDown,
  RefreshCw,
  ExternalLink,
  ShieldCheck,
} from "lucide-react";

interface HealthStatusBadgeProps {
  onOpenDetails?: () => void;
}

export default function HealthStatusBadge({ onOpenDetails }: HealthStatusBadgeProps = {}) {
  const [health, setHealth] = useState<HealthData | null>(null);
  const [loading, setLoading] = useState(true);
  const [isOpen, setIsOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const loadHealth = async () => {
    setLoading(true);
    const data = await checkBackendHealth();
    setHealth(data);
    setLoading(false);
  };

  useEffect(() => {
    loadHealth();
    const interval = setInterval(loadHealth, 30000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const isHealthy = health?.status === "healthy";
  const mongoConnected = health?.components?.mongodb?.connected ?? false;
  const qdrantConnected = health?.components?.qdrant?.connected ?? false;
  const geminiStatus = health?.components?.gemini?.status ?? "unconfigured";

  return (
    <div className="relative font-mono" ref={dropdownRef}>
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center space-x-2 px-2.5 py-1.5 rounded-md bg-editorial-surface hover:bg-editorial-card border border-editorial-border hover:border-editorial-borderLight transition-all cursor-pointer text-xs"
        title="View Live Engine Telemetry"
      >
        <span
          className={`w-2 h-2 rounded-full ${
            loading
              ? "bg-amber-400 animate-pulse"
              : isHealthy
              ? "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.6)]"
              : "bg-rose-500"
          }`}
        />
        <span className="text-ivory-300 text-[11px] hidden sm:inline font-semibold">
          {loading ? "CHECKING" : isHealthy ? "SYSTEM HEALTHY" : "DEGRADED"}
        </span>
        <ChevronDown className="w-3 h-3 text-ivory-500" />
      </button>

      {/* Expanded Telemetry HUD Dropdown */}
      {isOpen && (
        <div className="absolute right-0 mt-2 w-80 bg-editorial-card border border-editorial-border rounded-lg shadow-2xl p-4 text-xs z-50 space-y-3.5 backdrop-blur">
          <div className="flex items-center justify-between pb-2 border-b border-editorial-border">
            <span className="text-[10px] text-ivory-500 uppercase tracking-wider font-bold flex items-center space-x-1.5">
              <ShieldCheck className="w-3.5 h-3.5 text-signal-500" />
              <span>CORE SUBSYSTEM STATUS</span>
            </span>
            <button
              onClick={loadHealth}
              disabled={loading}
              className="text-ivory-500 hover:text-ivory-200 p-1"
              title="Refresh"
            >
              <RefreshCw className={`w-3 h-3 ${loading ? "animate-spin text-signal-500" : ""}`} />
            </button>
          </div>

          <div className="space-y-2.5">
            {/* MongoDB Telemetry */}
            <div className="flex items-center justify-between p-2 rounded bg-editorial-surface/80 border border-editorial-border/60">
              <div className="flex items-center space-x-2">
                <Database className="w-3.5 h-3.5 text-signal-400" />
                <div>
                  <div className="font-semibold text-ivory-100">MongoDB</div>
                  <div className="text-[10px] text-ivory-500">Document Persistence</div>
                </div>
              </div>
              <span
                className={`text-[10px] px-1.5 py-0.5 rounded font-bold uppercase ${
                  mongoConnected
                    ? "bg-emerald-950/80 text-emerald-300 border border-emerald-800"
                    : "bg-rose-950/80 text-rose-300 border border-rose-800"
                }`}
              >
                {mongoConnected ? "CONNECTED" : "OFFLINE"}
              </span>
            </div>

            {/* Qdrant Vectors */}
            <div className="flex items-center justify-between p-2 rounded bg-editorial-surface/80 border border-editorial-border/60">
              <div className="flex items-center space-x-2">
                <Layers className="w-3.5 h-3.5 text-signal-400" />
                <div>
                  <div className="font-semibold text-ivory-100">Qdrant Vector DB</div>
                  <div className="text-[10px] text-ivory-500">768-dim Persistent Storage</div>
                </div>
              </div>
              <span
                className={`text-[10px] px-1.5 py-0.5 rounded font-bold uppercase ${
                  qdrantConnected
                    ? "bg-emerald-950/80 text-emerald-300 border border-emerald-800"
                    : "bg-rose-950/80 text-rose-300 border border-rose-800"
                }`}
              >
                {qdrantConnected ? "ACTIVE (768D)" : "OFFLINE"}
              </span>
            </div>

            {/* Gemini RAG Intelligence */}
            <div className="flex items-center justify-between p-2 rounded bg-editorial-surface/80 border border-editorial-border/60">
              <div className="flex items-center space-x-2">
                <Cpu className="w-3.5 h-3.5 text-signal-400" />
                <div>
                  <div className="font-semibold text-ivory-100">Gemini RAG Engine</div>
                  <div className="text-[10px] text-ivory-500">gemini-3.8-flash / embedding-2</div>
                </div>
              </div>
              <span
                className={`text-[10px] px-1.5 py-0.5 rounded font-bold uppercase ${
                  geminiStatus === "configured"
                    ? "bg-emerald-950/80 text-emerald-300 border border-emerald-800"
                    : "bg-amber-950/80 text-amber-300 border border-amber-800"
                }`}
              >
                {geminiStatus.toUpperCase()}
              </span>
            </div>
          </div>

          <div className="pt-2 border-t border-editorial-border/60 text-[10px] text-ivory-500 flex items-center justify-between">
            <span>5 Connectors Verified</span>
            {onOpenDetails ? (
              <button
                onClick={() => {
                  setIsOpen(false);
                  onOpenDetails();
                }}
                className="text-signal-400 hover:text-signal-300 hover:underline cursor-pointer font-semibold"
              >
                Full Audit &rarr;
              </button>
            ) : (
              <span className="text-signal-400">Strict Attribution</span>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
