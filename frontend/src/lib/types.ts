export interface User {
  id: string;
  full_name: string;
  email: string;
  institution?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface ResearchQuestion {
  id: string;
  question_text: string;
  objectives?: string | null;
  parsed_objective?: string | null;
  keywords?: string[] | null;
}

export interface ResearchProject {
  id: string;
  title: string;
  domain: string;
  status: string;
  current_agent?: string | null;
  progress: number;
  ai_provider: string;
  is_demo_mode: boolean;
  revision_count: number;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
  questions: ResearchQuestion[];
}

export interface DashboardActivity {
  id: string;
  project_id: string;
  project_title: string;
  agent_name: string;
  status: string;
  summary: string;
  timestamp: string;
}

export interface DashboardStats {
  total_projects: number;
  completed_projects: number;
  active_workflows: number;
  uploaded_datasets: number;
  recent_projects: ResearchProject[];
  recent_activity: DashboardActivity[];
}

export interface AgentExecution {
  id: string;
  agent_key: string;
  agent_name: string;
  responsibility: string;
  step_order: number;
  status: string;
  progress: number;
  output_summary?: string | null;
  output_data?: Record<string, unknown> | null;
  error_message?: string | null;
  is_demo_mode: boolean;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface ResearchTask {
  id: string;
  agent_name: string;
  task_title: string;
  description: string;
  status: string;
  priority: number;
}

export interface WorkflowStatus {
  project_id: string;
  status: string;
  current_agent?: string | null;
  progress: number;
  is_demo_mode: boolean;
  revision_count: number;
  error_message?: string | null;
  agents: AgentExecution[];
  tasks: ResearchTask[];
}

export interface LiteraturePaper {
  id: string;
  title: string;
  authors: string[];
  publication_year?: number | null;
  publication_date?: string | null;
  journal?: string | null;
  doi?: string | null;
  source_url?: string | null;
  source_api: string;
  abstract?: string | null;
  key_findings?: string | null;
  research_gaps?: string | null;
  relevance_score?: number | null;
  relevance_explanation?: string | null;
  full_text_available: boolean;
  citation_count?: number | null;
}

export interface DatasetAnalysis {
  id: string;
  dataset_id: string;
  summary: string;
  column_info: Array<{
    name: string;
    dtype: string;
    role: string;
    non_null_count: number;
    missing_count: number;
    missing_pct: number;
    unique_count: number;
    sample_values: unknown[];
  }>;
  missing_value_report: {
    total_missing_cells: number;
    missing_percentage: number;
    by_column: Record<string, { missing_count: number; missing_pct: number }>;
  };
  duplicate_count: number;
  descriptive_stats: {
    numeric: Record<string, Record<string, number | null>>;
    categorical: Record<string, { count: number; unique: number; top_value: string | null; top_freq: number }>;
  };
  correlation_matrix: Record<string, Record<string, number | null>>;
  data_quality_issues: string[];
  chart_data: {
    missingness_chart: Array<{ column: string; missing: number; complete: number; missing_pct: number }>;
    distributions: Array<{ column: string; bins: Array<{ bin: string; count: number }> }>;
    categorical_breakdowns: Array<{ column: string; categories: Array<{ name: string; count: number }> }>;
    scatter_pairs: Array<{ x_col: string; y_col: string; correlation: number; points: Array<{ x: number; y: number }> }>;
    correlation_bars: Array<{ pair: string; r: number; abs_r: number }>;
  };
  observations: string[];
  created_at: string;
}

export interface UploadedDataset {
  id: string;
  project_id: string;
  original_filename: string;
  file_type: string;
  file_size_bytes: number;
  row_count: number;
  column_count: number;
  columns_schema?: Array<{ name: string; dtype: string; role: string; non_null: number; missing: number; unique: number }> | null;
  preview_rows?: Array<Record<string, unknown>> | null;
  created_at: string;
  latest_analysis?: DatasetAnalysis | null;
}

export interface ResearchHypothesis {
  id: string;
  title: string;
  research_hypothesis: string;
  null_hypothesis: string;
  alternative_hypothesis: string;
  scientific_reasoning: string;
  supporting_evidence: string[];
  limitations: string[];
  created_at: string;
}

export interface StatisticalTestResult {
  test_name: string;
  variables: string[];
  n: number;
  statistic: number | null;
  statistic_label: string;
  p_value: number | null;
  significant_at_0_05: boolean;
  summary: string;
  r_squared?: number | null;
  adj_r_squared?: number | null;
  coefficients?: Array<{ term: string; coefficient: number | null; std_err: number | null; t_stat: number | null; p_value: number | null }>;
}

export interface Experiment {
  id: string;
  experimental_design: string;
  methodology: string;
  independent_variables: string[];
  dependent_variables: string[];
  control_variables: string[];
  recommended_statistical_tests: Array<{ name: string; rationale: string }>;
  statistical_results: {
    has_computable_results: boolean;
    numeric_variables?: string[];
    categorical_variables?: string[];
    normality_checks?: Array<{ variable: string; test: string; n: number; statistic: number | null; p_value: number | null; normal_at_0_05: boolean }>;
    tests_executed?: StatisticalTestResult[];
  };
  interpretation: string;
  is_simulated_lab_note: string;
  created_at: string;
}

export interface ValidationResult {
  id: string;
  validation_status: string;
  evidence_quality: string;
  confidence_score: number;
  consistency_check: string;
  citation_check: string;
  statistical_check: string;
  identified_issues: string[];
  recommendations: string[];
  confidence_limitations: string[];
  revision_requested: boolean;
  human_verification_required: boolean;
  created_at: string;
}

export interface ResearchReport {
  id: string;
  project_id: string;
  title: string;
  sections: Record<string, string>;
  tables_data: Array<{ title: string; headers: string[]; rows: Array<Array<string | number>> }>;
  charts_summary: DatasetAnalysis["chart_data"];
  references: Array<{
    title: string;
    authors: string[];
    publication_year?: number | null;
    doi?: string | null;
    source_url?: string | null;
    source_api?: string;
    full_text_available?: boolean;
  }>;
  validation_status: string;
  is_demo_mode: boolean;
  created_at: string;
  updated_at: string;
}

export interface ProviderStatus {
  provider: "groq" | "openai" | "anthropic";
  model_name: string;
  configured: boolean;
  source: "user" | "environment" | "none";
  masked_key: string;
  is_active: boolean;
  last_tested_at?: string | null;
  last_test_status?: string | null;
}
