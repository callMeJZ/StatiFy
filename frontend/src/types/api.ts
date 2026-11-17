export type ServiceStatus = { status: string };
export type AuthenticatedUser = { id: string; supabase_user_id: string; email: string | null };

export type VariableType = "categorical" | "ordinal" | "numerical";
export type Dataset = {
  id: string;
  name: string;
  source_type: string;
  row_count: number;
  column_count: number;
  created_at: string;
  updated_at: string;
};
export type DatasetColumn = { id: string; name: string; position: number; variable_type: VariableType | null };
export type DatasetDetail = Dataset & { columns: DatasetColumn[] };
export type DatasetPreview = { dataset_id: string; total_rows: number; limit: number; offset: number; columns: DatasetColumn[]; rows: { id: string; row_number: number; values: Record<string, unknown> }[] };
export type DatasetSummary = { dataset_id: string; row_count: number; column_count: number; has_missing_values: boolean; has_invalid_values: boolean; columns: { name: string; variable_type: VariableType | null; total_count: number; missing_count: number; invalid_count: number; unique_count: number }[] };
export type GuestPreview = { name: string; source_type: string; row_count: number; column_count: number; columns: { name: string; position: number; variable_type: VariableType }[]; rows: { row_number: number; values: Record<string, unknown> }[]; summary: Omit<DatasetSummary, "dataset_id"> };
export type AnalysisValidation = { analysis_type: string; label: string; allowed: boolean; reason: string | null; warnings: string[] };
export type AnalysisResult = { is_stale?: boolean; id: string; analysis_type: string; result_payload: Record<string, unknown>; created_at: string };
export type Report = { id: string; dataset_id: string; name: string; created_at: string };
export type DescriptiveStatistics = {
  column: string;
  variable_type: VariableType | null;
  n: number;
  missing_count: number;
  invalid_count: number;
  frequency: Record<string, number>;
  percentage: Record<string, number>;
  mode: unknown[];
  mean: number | null;
  median: number | null;
  minimum: number | null;
  maximum: number | null;
  range: number | null;
  variance: number | null;
  standard_deviation: number | null;
  variance_type: "sample" | "population" | null;
  notes: string[];
};
export type ChiSquareResult = {
  analysis_result_id: string;
  row_variable: string;
  column_variable: string;
  contingency_table: CrossTabulationResult;
  expected: number[][];
  statistic: number;
  degrees_of_freedom: number;
  p_value: number;
  alpha: number;
  significant: boolean;
  decision: string;
  interpretation: string;
  conditions: { minimum_expected_count: number; cells_below_five: number; total_cells: number; percent_cells_below_five: number; met: boolean; warnings: string[] };
};

export type CrossTabulationResult = {
  row_variable: string;
  column_variable: string;
  row_labels: string[];
  column_labels: string[];
  observed: number[][];
  row_totals: number[];
  column_totals: number[];
  grand_total: number;
  row_percentages: number[][];
  column_percentages: number[][];
  total_percentages: number[][];
};

type StatisticalResult = {
  analysis_result_id: string;
  alpha: number;
  significant: boolean;
  decision: string;
  interpretation: string;
};

export type OneSampleTTestResult = StatisticalResult & {
  variable: string;
  n: number;
  mean: number;
  reference_value: number;
  mean_difference: number;
  standard_error: number;
  t_statistic: number;
  degrees_of_freedom: number;
  p_value: number;
  confidence_interval: number[];
  conditions: { sample_size_adequate: boolean; normality_note: string; additional_warnings: string[] };
};

export type LeveneResult = { f_statistic: number | null; p_value: number | null; equal_variances: boolean };

export type IndependentTTestResult = StatisticalResult & {
  numerical_variable: string;
  grouping_variable: string;
  group_labels: string[];
  group_ns: number[];
  group_means: number[];
  group_std_devs: number[];
  mean_difference: number;
  t_statistic: number;
  degrees_of_freedom: number;
  p_value: number;
  confidence_interval: number[];
  variant: string;
  conditions: { sample_sizes_adequate: boolean; normality_notes: Record<string, string>; levene_test: LeveneResult; variance_note: string; additional_warnings: string[] };
};

export type PairedTTestResult = StatisticalResult & {
  variable1: string;
  variable2: string;
  n_pairs: number;
  mean1: number;
  mean2: number;
  mean_difference: number;
  std_dev_difference: number;
  standard_error: number;
  t_statistic: number;
  degrees_of_freedom: number;
  p_value: number;
  confidence_interval: number[];
  conditions: { n_pairs: number; sample_size_adequate: boolean; normality_note: string; additional_warnings: string[] };
};

export type OneWayAnovaResult = StatisticalResult & {
  numerical_variable: string;
  grouping_variable: string;
  group_summaries: { label: string; n: number; mean: number; std_dev: number; minimum: number; maximum: number }[];
  n_total: number;
  k_groups: number;
  ss_between: number;
  ss_within: number;
  ms_between: number;
  ms_within: number;
  f_statistic: number;
  df_between: number;
  df_within: number;
  p_value: number;
  conditions: { groups_sufficient: boolean; observations_sufficient: boolean; levene_test: LeveneResult; variance_note: string; normality_notes: Record<string, string>; additional_warnings: string[] };
  post_hoc: { group1: string; group2: string; mean_difference: number; t_statistic: number; p_value: number; bonferroni_alpha: number; significant: boolean }[] | null;
};

export type SimpleLinearRegressionResult = StatisticalResult & {
  inference_available?: boolean;
  predictor: string;
  outcome: string;
  n: number;
  slope: number;
  intercept: number;
  equation: string;
  r_squared: number;
  adjusted_r_squared: number;
  standard_error_estimate: number;
  standard_error_slope: number;
  f_statistic: number | null;
  f_p_value: number | null;
  t_statistic: number | null;
  t_p_value: number | null;
  slope_confidence_interval: number[];
  residual_std_dev: number;
  conditions: { sufficient_observations: boolean; predictor_has_variance: boolean; r_squared_note: string; normality_note: string; additional_warnings: string[] };
  observed_x: number[];
  observed_y: number[];
  fitted_line: { x_min: number; x_max: number; y_min: number; y_max: number };
};

export type MultipleLinearRegressionResult = StatisticalResult & {
  predictors: string[];
  outcome: string;
  n: number;
  excluded_rows: number;
  degrees_of_freedom: number;
  coefficients: { variable: string; is_intercept: boolean; estimate: number; standard_error: number | null; t_statistic: number | null; p_value: number | null; confidence_interval: number[]; vif: number | null }[];
  equation: string;
  r_squared: number;
  adjusted_r_squared: number;
  standard_error_estimate: number;
  f_statistic: number | null;
  f_p_value: number | null;
  inference_available: boolean;
  conditions: { sufficient_observations: boolean; full_rank: boolean; normality_note: string; additional_warnings: string[] };
  // Older saved results predate predictor plotting data.
  observed_x?: number[][];
  predictor_correlations?: { predictor: string; pearson_r: number; slope: number; intercept: number }[];
  calculations?: Record<string, unknown>;
  observed_y: number[];
  fitted_y: number[];
  residuals: number[];
};

export type GuestRunResponse =
  | { method: "descriptive"; data: DescriptiveStatistics[] }
  | { method: "cross_tabulation"; data: CrossTabulationResult }
  | { method: "chi_square_test_of_independence"; data: ChiSquareResult }
  | { method: "one_sample_ttest"; data: OneSampleTTestResult }
  | { method: "independent_ttest"; data: IndependentTTestResult }
  | { method: "paired_ttest"; data: PairedTTestResult }
  | { method: "one_way_anova"; data: OneWayAnovaResult }
  | { method: "simple_linear_regression"; data: SimpleLinearRegressionResult }
  | { method: "multiple_linear_regression"; data: MultipleLinearRegressionResult };

