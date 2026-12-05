import { useEffect, useState } from "react";

export interface Marks {
  favorite: boolean;
  tags: string[];
  note: string;
}

export interface Run extends Marks {
  id: string;
  path: string;
  root: string;
  parent: string | null;
  lint_findings: number | null;
  fingerprint: string;
  name: string;
  prompt: string;
  set: string | null;
  collection: string | null;
  arm: string | null;
  prompt_id: string | null;
  style: string | null;
  drop_name: string;
  harness: string;
  created_at: string;
  iteration_count: number;
  cover: string | null;
  rotations: string[];
}

export interface Render {
  name: string;
  url: string;
}

export interface Iteration {
  index: number;
  renders: Render[];
  cover: string | null;
  blueprint: string | null;
  lint: string | null;
}

export interface Score {
  label: string;
  line: string;
  score: number;
  reason: string;
}

export interface RunLink {
  id: string;
  prompt: string | null;
}

export interface RunDetail extends Run {
  seed_text: string;
  iterations: Iteration[];
  schematic: string | null;
  judge_scores: Score[];
  parent_run: (RunLink & { exists: boolean }) | null;
  children: RunLink[];
  remix_command: string | null;
  remix_unavailable: string | null;
}

export interface Collection {
  run_count: number;
  name: string;
  path: string;
  root: string;
}

export interface Coordinates {
  x: number;
  y: number;
  z: number;
}

export interface Finding extends Coordinates {
  blueprint?: Coordinates;
  detail: string;
}

export interface Check {
  count: number;
  unit: string;
  first: Finding[];
}

export interface LintReport {
  clean: number;
  findings: number;
  checks: Record<string, Check>;
  raw: { share: number; ceiling: number; over: boolean } | null;
  carve?: { share: number } | null;
}

export async function readJson<T>(response: Response): Promise<T> {
  return response.json();
}

export async function readBlueprint(response: Response): Promise<string> {
  return response.text();
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isCoordinates(value: unknown): value is Record<string, unknown> & Coordinates {
  return isObject(value) && Number.isInteger(value.x) && Number.isInteger(value.y) && Number.isInteger(value.z);
}

function isCheck(value: unknown): value is Check {
  return isObject(value) && Number.isInteger(value.count) && typeof value.unit === "string" &&
    Array.isArray(value.first) && value.first.every((finding: unknown) =>
      isCoordinates(finding) && typeof finding.detail === "string" &&
      (finding.blueprint === undefined || isCoordinates(finding.blueprint)),
    );
}

function isLintReport(value: unknown): value is LintReport {
  if (!isObject(value)) return false;
  const { clean, findings, checks, raw, carve } = value;
  return Number.isInteger(clean) && Number.isInteger(findings) &&
    isObject(checks) && Object.values(checks).every(isCheck) &&
    (raw === null || (isObject(raw) && Number.isFinite(raw.share) &&
      Number.isFinite(raw.ceiling) && typeof raw.over === "boolean")) &&
    (carve == null || (isObject(carve) && Number.isFinite(carve.share)));
}

export async function readLint(response: Response): Promise<LintReport | null> {
  const data: unknown = await response.json();
  return isLintReport(data) ? data : null;
}

export interface Resource<T> {
  data?: T;
  error?: number;
  refreshing: boolean;
  retry: () => void;
}

export function useResource<T>(
  url: string | null,
  read: (response: Response) => Promise<T> = readJson<T>,
  revision = 0,
): Resource<T> {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{
    url: string;
    attempt: number;
    revision: number;
    data?: T;
    error?: number;
  }>();
  useEffect(() => {
    if (!url) return;
    const request = new AbortController();
    async function load(address: string) {
      let status = 0;
      try {
        const response = await fetch(address, { signal: request.signal });
        if (!response.ok) {
          status = response.status;
          throw new Error(response.statusText);
        }
        const data = await read(response);
        if (!request.signal.aborted) setResult({ url: address, attempt, revision, data });
      } catch {
        if (!request.signal.aborted) setResult({ url: address, attempt, revision, error: status });
      }
    }
    void load(url);
    return () => request.abort();
  }, [url, attempt, read, revision]);

  const current = result?.url === url && result.attempt === attempt ? result : undefined;
  return {
    data: current?.data,
    error: current?.error,
    refreshing: current?.data !== undefined && current.revision !== revision,
    retry: () => setAttempt((n) => n + 1),
  };
}

export class WriteError extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

export async function writeJson<T>(url: string, method: "PUT" | "POST", body: object): Promise<T> {
  const response = await fetch(url, {
    method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!response.ok) {
    const result: unknown = await response.json().catch(() => null);
    throw new WriteError(response.status, isObject(result) && typeof result.error === "string"
      ? result.error : `Studio returned HTTP ${response.status}`);
  }
  return response.json();
}

export function byNewest(rows: Run[]): Run[] {
  return [...rows].sort((a, b) => {
    const age = Date.parse(b.created_at) - Date.parse(a.created_at);
    return age || (a.id < b.id ? -1 : Number(a.id > b.id));
  });
}

export function title(run: Run): string {
  return run.prompt.trim() ? run.prompt : run.name;
}

export function provenance(run: Run, selectedSet = ""): string {
  return [run.set === selectedSet ? null : run.set, run.arm, run.prompt_id]
    .filter(Boolean).join(" · ");
}
