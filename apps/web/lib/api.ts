export type Experiment = Record<string, unknown> & {
  id: string;
  status: string;
  manifest_hash: string;
  created_at: string;
  planned_rollouts: number;
  observed_rollouts: number;
  plan: {
    config: {
      name?: string;
      model?: { repo_id?: string; revision?: string | null };
      environment?: { id?: string; revision?: string | null };
      tasks?: string[];
    };
  };
};

export type Registry = { items: Experiment[]; total: number };

export type RobustnessMetric = {
  perturbation: string;
  severity: string;
  paired_n: number;
  paired_breakage_rate: number | null;
  paired_breakage_denominator: number;
  baseline_success_to_perturbed_failure: number;
  baseline_failure_to_perturbed_success: number;
  absolute_degradation: number | null;
  baseline: { n: number; successes: number; rate: number; wilson_95: [number, number] | null } | null;
  perturbed: { n: number; successes: number; rate: number; wilson_95: [number, number] | null } | null;
};

export type Summary = {
  experiment_id: string;
  provenance?: { kind?: string };
  results_available: boolean;
  source_rollout_count: number;
  valid_policy_outcomes: number;
  matched_perturbation_pairs: number;
  baseline_metrics: { n: number; successes: number; rate: number; wilson_95: [number, number] | null } | null;
  robustness_metrics: RobustnessMetric[];
  task_metrics: Record<string, { n: number; successes: number; rate: number; wilson_95: [number, number] | null }>;
  failure_class_counts: Record<string, number>;
  failure_cases: Array<{ rollout_id: string; task_id: string; perturbation: string | null; severity: string; primary_class: string; onset_s: number | null; evidence: string[] }>;
  engineering_verdict: { verdict: string; rule_version: string; reasons: string[]; criteria: Record<string, number> };
  remediation_recommendations: Array<{ title: string; suggested_remediation: string; affected_rollout_count: number }>;
};

export type Rollout = {
  rollout_id: string;
  task_id: string;
  seed: number;
  condition: "nominal" | "perturbed";
  perturbation: string | null;
  severity: string;
  observation: {
    outcome_status: string;
    success: boolean | null;
    classification?: { primary_class?: string; onset_s?: number | null; evidence?: string[] };
    video_artifact?: string | null;
    telemetry_artifact?: string | null;
  } | null;
};

export type Capabilities = {
  simulation: { available: boolean; reason: string };
  perturbations: string[];
  persistence: string;
  results: string;
};

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, { ...init, cache: "no-store" });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.message ?? `${response.status} ${response.statusText}`);
  }
  return response.json() as Promise<T>;
}
