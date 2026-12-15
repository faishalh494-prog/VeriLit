# VeriLit — Project Problem Statement

## Project domain

Artificial Intelligence / Research Intelligence / Education Technology

## Problem

Academic and technical research often requires searching multiple papers, comparing findings, preserving limitations, and preparing a concise report. In an AI-assisted workflow, a polished summary can still be difficult to audit: source metadata may be inconsistent, a generated claim may not be supported by the cited abstract, a quotation may not match the original source text, or a rejected claim may reappear during synthesis.

The core problem is therefore not simply finding papers. It is maintaining a traceable relationship between each reported factual claim and the source evidence that supports it, while making uncertainty visible when evidence is incomplete.

## Proposed solution

VeriLit is an evidence-governed agentic research workspace. It uses a custom Python orchestrator to coordinate research planning, OpenAlex abstract discovery, claim extraction, advisory semantic assessment, deterministic evidence verification, and constrained report synthesis. A final independent validator checks report content against the accepted claims and source registry. If the available evidence does not satisfy the configured checks, VeriLit can abstain instead of presenting unsupported findings as established facts.

The system offers a Streamlit workspace for research input, plan trace, sources, claims and evidence, final report, verification status, run health, and downloads. DEMO_MODE uses clearly identified fixtures; LIVE_MODE is designed to use the configured IBM watsonx.ai / Granite integration and OpenAlex retrieval.

## Intended value

- Improve source and claim traceability.
- Make evidence spans inspectable rather than relying only on generated citations.
- Separate model-based interpretation from deterministic acceptance checks.
- Reduce rejected-claim leakage into final narrative sections.
- Make uncertainty and abstention visible.
- Provide reproducible local tests and an explicit distinction between demo fixtures and live model results.

## Scope and limitations

The current research pipeline is based on OpenAlex metadata and abstracts; it does not retrieve or verify full-text papers. It is not a systematic-review engine and does not guarantee exhaustive literature coverage, peer review, zero hallucinations, or perfect factual accuracy. Live IBM/OpenAlex behavior must be separately verified with authorized credentials and quota. DEMO_MODE outputs are illustrative fixture results, not live research findings.
