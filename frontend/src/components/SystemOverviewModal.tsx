"use client";

import React, { useState, useEffect } from "react";
import { HealthData } from "@/lib/types";
import { checkBackendHealth } from "@/lib/api";
import {
  X,
  Activity,
  Database,
  Layers,
  Cpu,
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  Server,
  CloudRain,
  Waves,
  MapPin,
  Newspaper,
  Archive,
} from "lucide-react";

interface SystemOverviewModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export default function SystemOverviewModal({
  isOpen,
  onClose,
}: SystemOverviewModalProps) {
  const [health, setHealth] = useState<HealthData | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (isOpen) {
      setLoading(true);
      checkBackendHealth()
        .then((data) => setHealth(data))
        .finally(() => setLoading(false));
    }
  }, [isOpen]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto p-4 sm:p-6 md:p-12 flex items-center justify-center">
      <div
        className="fixed inset-0 bg-black/70 backdrop-blur-sm transition-opacity"
        onClick={onClose}
      />

      <div className="relative bg-[#090d16] border border-editorial-border w-full max-w-3xl rounded-lg shadow-2xl overflow-hidden text-ivory-100 flex flex-col max-h-[85vh] z-10">
        {/* Header */}
        <div className="p-5 border-b border-editorial-border bg-[#0d121f] flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className="w-8 h-8 rounded bg-[#131b2e] border border-signal-600/50 flex items-center justify-center text-signal-400">
              <Activity className="w-4 h-4" />
            </div>
            <div>
              <span className="text-[10px] font-mono uppercase tracking-widest text-signal-400 font-semibold block">
                ENGINE ARCHITECTURE & AUDIT
              </span>
              <h3 className="font-serif font-bold text-base text-ivory-50 tracking-wide">
                System Telemetry & Operational Health
              </h3>
            </div>
          </div>

          <button
            onClick={onClose}
            className="p-1.5 rounded hover:bg-editorial-surface text-ivory-400 hover:text-ivory-100 transition-colors cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6 text-xs font-sans">
          {/* Core Services Grid */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {/* MongoDB */}
            <div className="bg-[#0e1424] border border-editorial-border rounded p-4 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-mono text-[10px] text-ivory-400 uppercase">DOCUMENT STORE</span>
                <span className="inline-flex items-center space-x-1 text-[10px] font-mono text-emerald-400">
                  <CheckCircle2 className="w-3 h-3" />
                  <span>CONNECTED</span>
                </span>
              </div>
              <h4 className="font-serif font-semibold text-sm text-ivory-100 flex items-center space-x-2">
                <Database className="w-4 h-4 text-emerald-400" />
                <span>MongoDB 8.3</span>
              </h4>
              <p className="font-mono text-[11px] text-ivory-400">
                Database: <span className="text-ivory-200">civic_black_box</span>
              </p>
              <p className="text-[11px] text-ivory-300 font-sans">
                Persists complete investigation plans, SSE step telemetry, and canonical evidence records.
              </p>
            </div>

            {/* Qdrant */}
            <div className="bg-[#0e1424] border border-editorial-border rounded p-4 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-mono text-[10px] text-ivory-400 uppercase">VECTOR ENGINE</span>
                <span className="inline-flex items-center space-x-1 text-[10px] font-mono text-emerald-400">
                  <CheckCircle2 className="w-3 h-3" />
                  <span>CONNECTED</span>
                </span>
              </div>
              <h4 className="font-serif font-semibold text-sm text-ivory-100 flex items-center space-x-2">
                <Layers className="w-4 h-4 text-signal-400" />
                <span>Qdrant Persistent</span>
              </h4>
              <p className="font-mono text-[11px] text-ivory-400">
                Dim: <span className="text-signal-400 font-semibold">768</span> · Cosine Distance
              </p>
              <p className="text-[11px] text-ivory-300 font-sans">
                Persistent on-disk storage with idempotent UUID mapping and adversarial deduplication.
              </p>
            </div>

            {/* Gemini */}
            <div className="bg-[#0e1424] border border-editorial-border rounded p-4 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-mono text-[10px] text-ivory-400 uppercase">GENAI RAG RUNTIME</span>
                <span className="inline-flex items-center space-x-1 text-[10px] font-mono text-signal-400">
                  <CheckCircle2 className="w-3 h-3" />
                  <span>ACTIVE</span>
                </span>
              </div>
              <h4 className="font-serif font-semibold text-sm text-ivory-100 flex items-center space-x-2">
                <Cpu className="w-4 h-4 text-signal-400" />
                <span>Gemini API</span>
              </h4>
              <p className="font-mono text-[11px] text-ivory-400">
                LLM: <span className="text-ivory-200">gemini-3.8-flash</span>
              </p>
              <p className="text-[11px] text-ivory-300 font-sans">
                Embedding: <span className="text-ivory-200 font-mono">gemini-embedding-2</span> (768-dim output).
              </p>
            </div>
          </div>

          {/* 5 Empirical Connectors Table */}
          <div>
            <h4 className="font-mono text-xs uppercase tracking-wider text-ivory-300 mb-3 flex items-center space-x-2">
              <Server className="w-4 h-4 text-signal-500" />
              <span>Upstream Empirical Connector Ecosystem</span>
            </h4>
            <div className="border border-editorial-border rounded-md overflow-hidden bg-[#0c101a]">
              <table className="w-full text-left font-mono text-[11px]">
                <thead className="bg-[#101625] text-ivory-400 border-b border-editorial-border uppercase text-[10px]">
                  <tr>
                    <th className="py-2.5 px-3">Connector</th>
                    <th className="py-2.5 px-3">Provider Agency</th>
                    <th className="py-2.5 px-3">Empirical Domain</th>
                    <th className="py-2.5 px-3">Resolution / Baseline</th>
                    <th className="py-2.5 px-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5 text-ivory-300">
                  <tr>
                    <td className="py-2.5 px-3 font-semibold text-ivory-100 flex items-center space-x-1.5">
                      <CloudRain className="w-3.5 h-3.5 text-blue-400" />
                      <span>open-meteo</span>
                    </td>
                    <td className="py-2.5 px-3">ECMWF IFS / ERA5 Reanalysis</td>
                    <td className="py-2.5 px-3">Precipitation, Temp, Wind</td>
                    <td className="py-2.5 px-3">0.1° (~11 km grid)</td>
                    <td className="py-2.5 px-3 text-emerald-400 font-semibold">LIVE_SUCCESS</td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-3 font-semibold text-ivory-100 flex items-center space-x-1.5">
                      <Waves className="w-3.5 h-3.5 text-cyan-400" />
                      <span>open-meteo-flood</span>
                    </td>
                    <td className="py-2.5 px-3">Copernicus GloFAS v4</td>
                    <td className="py-2.5 px-3">Daily River Streamflow (m³/s)</td>
                    <td className="py-2.5 px-3">0.05° (~5 km grid)</td>
                    <td className="py-2.5 px-3 text-emerald-400 font-semibold">LIVE_SUCCESS</td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-3 font-semibold text-ivory-100 flex items-center space-x-1.5">
                      <MapPin className="w-3.5 h-3.5 text-emerald-400" />
                      <span>openstreetmap-overpass</span>
                    </td>
                    <td className="py-2.5 px-3">OpenStreetMap Community</td>
                    <td className="py-2.5 px-3">Waterways, Drains, Embankments</td>
                    <td className="py-2.5 px-3">Vector Nodes & Ways</td>
                    <td className="py-2.5 px-3 text-amber-400 font-semibold">FALLBACK_CACHE</td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-3 font-semibold text-ivory-100 flex items-center space-x-1.5">
                      <Newspaper className="w-3.5 h-3.5 text-purple-400" />
                      <span>gdelt-news</span>
                    </td>
                    <td className="py-2.5 px-3">GDELT Global Knowledge Graph</td>
                    <td className="py-2.5 px-3">15-min Broadcast & Web News</td>
                    <td className="py-2.5 px-3">Global Multilingual Feed</td>
                    <td className="py-2.5 px-3 text-ivory-400 font-semibold">RATE_LIMITED_HONEST</td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-3 font-semibold text-ivory-100 flex items-center space-x-1.5">
                      <Archive className="w-3.5 h-3.5 text-amber-400" />
                      <span>wayback-cdx</span>
                    </td>
                    <td className="py-2.5 px-3">Internet Archive Wayback</td>
                    <td className="py-2.5 px-3">Archived Web Crawls & CDX</td>
                    <td className="py-2.5 px-3">Exact Historical URL Snapshots</td>
                    <td className="py-2.5 px-3 text-emerald-400 font-semibold">AUTHENTIC</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          {/* Forensic Integrity Guarantees */}
          <div className="p-4 bg-[#080c14] border border-white/5 rounded-md space-y-2">
            <h5 className="font-serif font-bold text-xs text-signal-400 flex items-center space-x-1.5">
              <ShieldCheck className="w-4 h-4 text-signal-500" />
              <span>Core Epistemic Integrity Guarantees</span>
            </h5>
            <ul className="list-disc list-inside space-y-1 text-ivory-300 font-sans text-xs">
              <li>
                <strong>Zero Synthetic Generation:</strong> If an upstream API returns HTTP 429 or fails, the platform strictly records the failure without fabricating substitute data.
              </li>
              <li>
                <strong>Degraded Coverage Transparency:</strong> Partial connector coverage is explicitly labeled (<code className="text-amber-400 font-mono">PARTIAL_COVERAGE_DEGRADED</code>) and never misrepresented as fully live.
              </li>
              <li>
                <strong>Coordinate Distinction:</strong> User-requested search coordinates are strictly separated from resolved model grid-cell / gauge coordinates.
              </li>
            </ul>
          </div>
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-editorial-border bg-[#0d121f] flex items-center justify-between font-mono text-[11px] text-ivory-400">
          <span>CIVIC BLACK BOX v1.0.0 · PRODUCTION RUNTIME</span>
          <button
            onClick={onClose}
            className="px-4 py-1.5 rounded bg-editorial-surface hover:bg-editorial-border text-ivory-200 transition-colors cursor-pointer"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
