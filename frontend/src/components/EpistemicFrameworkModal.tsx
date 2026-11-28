"use client";

import React from "react";
import {
  X,
  BookOpen,
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
  Scale,
  Compass,
  Layers,
  FileCheck2,
} from "lucide-react";

interface EpistemicFrameworkModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export default function EpistemicFrameworkModal({
  isOpen,
  onClose,
}: EpistemicFrameworkModalProps) {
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
              <BookOpen className="w-4 h-4" />
            </div>
            <div>
              <span className="text-[10px] font-mono uppercase tracking-widest text-signal-400 font-semibold block">
                FORENSIC PROTOCOL
              </span>
              <h3 className="font-serif font-bold text-base text-ivory-50 tracking-wide">
                Epistemic Separation & Scientific Standards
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
          {/* Principle 1: Physical vs Modelled Separation */}
          <div className="bg-[#0e1424] border border-editorial-border rounded p-4 space-y-2">
            <div className="flex items-center space-x-2 text-signal-400 font-serif font-semibold text-sm">
              <Compass className="w-4 h-4" />
              <span>1. Strict Separation of Modelled Reanalysis from Physical Sensors</span>
            </div>
            <p className="text-ivory-300 font-serif text-[13px] leading-relaxed">
              Global numerical weather models (ECMWF IFS/ERA5) provide indispensable retrospective estimates at ~0.1° grid resolution. However, they are mathematically generated reanalyses, not in-situ physical rain gauge instruments. Civic Black Box strictly distinguishes between numerical model grid-cell simulations and ground-truth physical sensor stations to eliminate false attribution.
            </p>
          </div>

          {/* Principle 2: Hydrological Streamflow vs Flood Stage */}
          <div className="bg-[#0e1424] border border-editorial-border rounded p-4 space-y-2">
            <div className="flex items-center space-x-2 text-cyan-400 font-serif font-semibold text-sm">
              <Scale className="w-4 h-4" />
              <span>2. Volumetric Discharge (m³/s) Decoupled from Flood Stage (Meters)</span>
            </div>
            <p className="text-ivory-300 font-serif text-[13px] leading-relaxed">
              River streamflow provided by Copernicus GloFAS measures volumetric flux rate in cubic meters per second (m³/s). This represents total water volume traversing a river cross-section per second. It cannot be conflated with river water level or gauge stage (measured in meters above mean sea level), which depends directly on channel geometry, sediment bathymetry, and local hydraulic structures.
            </p>
          </div>

          {/* Principle 3: Epistemic Taxonomy Matrix */}
          <div>
            <h4 className="font-mono text-xs uppercase tracking-wider text-ivory-300 mb-3 flex items-center space-x-2">
              <Layers className="w-4 h-4 text-signal-500" />
              <span>Epistemic Claim Classification Taxonomy</span>
            </h4>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 font-mono text-[11px]">
              <div className="p-3 bg-[#0c101a] border border-emerald-900/60 rounded space-y-1">
                <span className="text-emerald-400 font-bold uppercase block text-[10px]">
                  ● OBSERVATION (Empirical Fact)
                </span>
                <p className="text-ivory-300 font-sans text-xs">
                  Physical measurements or mathematical reanalyses directly extracted from verifiable scientific instrumentation.
                </p>
              </div>

              <div className="p-3 bg-[#0c101a] border border-blue-900/60 rounded space-y-1">
                <span className="text-blue-400 font-bold uppercase block text-[10px]">
                  ● REPORTED CLAIM (Attributed Media)
                </span>
                <p className="text-ivory-300 font-sans text-xs">
                  Public statements or journalism documented by news broadcasters with identifiable journalistic provenance.
                </p>
              </div>

              <div className="p-3 bg-[#0c101a] border border-amber-900/60 rounded space-y-1">
                <span className="text-amber-400 font-bold uppercase block text-[10px]">
                  ● ALLEGATION (Unverified Claim)
                </span>
                <p className="text-ivory-300 font-sans text-xs">
                  Third-party statements asserting administrative misconduct or unverified incident chronologies without empirical backing.
                </p>
              </div>

              <div className="p-3 bg-[#0c101a] border border-purple-900/60 rounded space-y-1">
                <span className="text-purple-400 font-bold uppercase block text-[10px]">
                  ● HYPOTHESIS & DATA GAP (Analytical Inference)
                </span>
                <p className="text-ivory-300 font-sans text-xs">
                  Logical inferences highlighting missing physical parameters (e.g. uncalibrated sluice gate discharge curves).
                </p>
              </div>
            </div>
          </div>

          {/* Principle 4: Cryptographic Provenance */}
          <div className="bg-[#0e1424] border border-editorial-border rounded p-4 space-y-2">
            <div className="flex items-center space-x-2 text-emerald-400 font-serif font-semibold text-sm">
              <FileCheck2 className="w-4 h-4" />
              <span>3. Cryptographic Immutability & Zero Fabrication Guarantee</span>
            </div>
            <p className="text-ivory-300 font-serif text-[13px] leading-relaxed">
              Every evidence record ingested into the Civic Black Box Qdrant vector space is signed with a deterministic SHA-256 digest of its canonical payload. If an upstream service is unreachable, Civic Black Box reports a failure; it will never hallucinate synthetic data points or simulate fictional sensor readings.
            </p>
          </div>
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-editorial-border bg-[#0d121f] flex items-center justify-between font-mono text-[11px] text-ivory-400">
          <span>CIVIC BLACK BOX FORENSIC METHODOLOGY v1.0</span>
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
