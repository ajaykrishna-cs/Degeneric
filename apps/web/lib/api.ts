/**
 * Typed client for the Degeneric ingestion API.
 *
 * Shapes mirror `packages/schemas/src/degeneric_schemas/ingestion.py`.
 * Only the fields the interface reads are typed here; the API sends more.
 */

/**
 * Empty base means the app proxy: Next forwards /api to the FastAPI service,
 * so the browser stays same-origin. Set NEXT_PUBLIC_API_BASE_URL only when the
 * API is served from another host.
 */
export const API_BASE_URL = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "").replace(/\/+$/, "");

export type IngestionStatus = "queued" | "processing" | "completed" | "failed";

export interface ErrorInfo {
  code: string;
  message: string;
  details?: unknown;
}

export interface IngestionStatusResponse {
  id: string;
  status: IngestionStatus;
  progress: number;
  message: string;
  original_url: string;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  error: ErrorInfo | null;
  result_url: string | null;
}

export interface DocumentSize {
  width: number;
  height: number;
}

export interface ElementBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface PageElement {
  role: string;
  selector: string;
  tag: string;
  text: string | null;
  box: ElementBox;
  heading_level?: number | null;
  href?: string | null;
  src?: string | null;
  alt?: string | null;
}

export interface RepeatedGroup {
  signature: string;
  role: string;
  count: number;
  selector: string;
  sample_text: string | null;
}

export interface StructureExtraction {
  sections: PageElement[];
  landmarks: PageElement[];
  hero: PageElement | null;
  headings: PageElement[];
  paragraphs: PageElement[];
  buttons: PageElement[];
  links: PageElement[];
  images: PageElement[];
  forms: PageElement[];
  repeated_groups: RepeatedGroup[];
  counts: Record<string, number>;
  heading_outline: number[];
}

export interface TypographyStyle {
  role: string;
  font_family: string;
  font_size_px: number;
  font_weight: number;
  line_height_px: number | null;
  color: string;
  element_count: number;
}

export interface HeadingType {
  level: number;
  font_family: string;
  font_size_px: number;
  font_weight: number;
  line_height_px: number | null;
  color: string;
}

export interface FontFamilyUsage {
  family: string;
  element_count: number;
}

export interface TypographyExtraction {
  styles: TypographyStyle[];
  families: FontFamilyUsage[];
  sizes_px: number[];
  headings: HeadingType[];
  body_text_px: number | null;
  body_line_height_px: number | null;
}

export interface ColorUsage {
  value: string;
  role: "text" | "background" | "border" | "accent";
  element_count: number;
}

export interface ColorExtraction {
  palette: ColorUsage[];
  text: ColorUsage[];
  background: ColorUsage[];
  border: ColorUsage[];
  accent: ColorUsage[];
}

export interface LayoutSample {
  role: string;
  width_px: number;
  height_px: number;
}

export interface SpacingValue {
  value_px: number;
  count: number;
}

export interface LayoutExtraction {
  samples: LayoutSample[];
  spacing_values: SpacingValue[];
  radii_px: number[];
  container_widths_px: number[];
  max_content_width_px: number | null;
}

export interface ImageAsset {
  url: string;
  alt: string | null;
  rendered_width: number;
  rendered_height: number;
  natural_width: number | null;
  natural_height: number | null;
  format: string | null;
}

export interface AssetExtraction {
  images: ImageAsset[];
  background_images: { url: string; selector: string }[];
}

export interface SiteStyles {
  typography: TypographyExtraction;
  colors: ColorExtraction;
  layout: LayoutExtraction;
  assets: AssetExtraction;
}

export interface DomStats {
  element_count: number;
  max_depth: number;
  text_length: number;
  document: DocumentSize;
  viewport: DocumentSize;
  has_horizontal_overflow: boolean;
}

export interface CaptureInfo {
  viewport: { name: string; width: number; height: number };
  screenshot_url: string | null;
  image_width: number;
  image_height: number;
  full_page: boolean;
  truncated: boolean;
  document: DocumentSize;
  http_status: number | null;
  final_url: string;
  captured_at: string;
}

export interface WebsiteMetadata {
  original_url: string;
  final_url: string;
  canonical_url: string | null;
  title: string | null;
  description: string | null;
  language: string | null;
  charset: string | null;
  favicon_url: string | null;
  viewport_meta: string | null;
  theme_hint?: string | null;
  http_status: number | null;
  redirect_count: number;
  document: DocumentSize;
  captured_at: string;
}

export interface RenderingInfo {
  engine: string;
  engine_version: string | null;
  user_agent: string | null;
  redirect_count: number;
  duration_ms: number;
  requested_at: string;
  completed_at: string;
}

export interface IngestionResult {
  id: string;
  status: "completed";
  website: WebsiteMetadata;
  captures: Record<string, CaptureInfo>;
  structure: Record<string, StructureExtraction>;
  styles: Record<string, SiteStyles>;
  dom: Record<string, DomStats>;
  rendering: RenderingInfo;
  completed_at: string;
}

export interface MultiPageFinding {
  id: string;
  dimension: Dimension;
  title: string;
  description: string;
  severity: Severity;
  confidence: number;
  analysis_method: "multi_page";
  evidence: FindingEvidence;
  limitations: string | null;
  pages_affected: string[];
  related_finding_ids: string[];
}

export interface MultiPageResult {
  pages: { result: IngestionResult; analysis: DesignAnalysis; intelligence: DesignIntelligence | null }[];
  comparison: {
    findings: MultiPageFinding[];
    summary: AnalysisSummary;
    limitations: string[];
    action_prompts: string[];
  };
  action_plan: ActionPlan | null;
}

/* ---- Phase 4 design intelligence (mirrors intelligence.py) ---- */

export type WebsiteCategory =
  | "saas"
  | "portfolio"
  | "ecommerce"
  | "editorial"
  | "corporate"
  | "creative_studio"
  | "blog"
  | "documentation"
  | "landing_page"
  | "other";

export type RecommendationPriority = "critical" | "high" | "medium" | "low";
export type ImpactLevel = "high" | "medium" | "low";
export type ImplementationEffort = "small" | "medium" | "large";
export type Authorship = "rules" | "model";
export type ReasoningStatus = "not_configured" | "completed" | "failed" | "unavailable";

export interface ContextSignal {
  kind: "metadata" | "structure" | "page_text" | "url";
  category: WebsiteCategory;
  value: string;
  weight: number;
  explanation: string;
}

export interface CategoryEstimate {
  category: WebsiteCategory;
  confidence: number;
  signals: ContextSignal[];
}

export interface WebsiteContext {
  primary_category: WebsiteCategory;
  primary_confidence: number;
  summary: string;
  ambiguous: boolean;
  alternatives: CategoryEstimate[];
  signals: ContextSignal[];
  method: "deterministic";
  limitations: string[];
}

export interface PrincipleRef {
  id: string;
  name: string;
  source: string;
  strength: "strong" | "moderate" | "practice";
}

export interface KeyObservation {
  text: string;
  kind: "measured" | "interpretation";
  finding_ids: string[];
}

export interface DesignRecommendation {
  id: string;
  title: string;
  dimension: Dimension;
  finding_ids: string[];
  measured_observations: string[];
  affected_elements: string[];
  interpretation: string;
  why_it_matters: string;
  suggested_improvement: string;
  expected_impact: string;
  impact: ImpactLevel;
  priority: RecommendationPriority;
  priority_reason: string;
  effort: ImplementationEffort;
  confidence: number;
  principles: PrincipleRef[];
  authored_by: Authorship;
  context_note: string | null;
}

export interface ValidationIssue {
  code: string;
  message: string;
  recommendation_id: string | null;
  action: "rejected" | "flagged" | "downgraded";
}

export interface RecommendationValidation {
  checked: string[];
  issues: ValidationIssue[];
  rejected: number;
  flagged: number;
  notes: string[];
}

export interface ReasoningInfo {
  provider: string;
  model: string | null;
  status: ReasoningStatus;
  prompt_version: string | null;
  calls: number;
  attempts: number;
  input_tokens: number;
  output_tokens: number;
  estimated_cost_usd: number;
  latency_ms: number;
  error: string | null;
}

export interface IntelligenceSummary {
  total: number;
  by_priority: Record<string, number>;
  by_dimension: Record<string, number>;
  top_recommendation_ids: string[];
}

export interface DesignIntelligence {
  id: string;
  status: "completed";
  context: WebsiteContext;
  key_observations: KeyObservation[];
  recommendations: DesignRecommendation[];
  summary: IntelligenceSummary;
  validation: RecommendationValidation;
  reasoning: ReasoningInfo;
  limitations: string[];
  engine: { name: string; version: string; prompt_versions: Record<string, string> };
  generated_at: string;
}

/* ---- Phase 5 screenshot analysis (mirrors screenshot.py) ---- */

export type ScreenshotMediaType = "image/png" | "image/jpeg" | "image/webp";

export interface ScreenshotAsset {
  filename: string;
  media_type: ScreenshotMediaType;
  width: number;
  height: number;
  bytes: number;
  image_url: string;
  uploaded_at: string;
}

export interface ScreenshotStatusResponse {
  id: string;
  status: IngestionStatus;
  progress: number;
  message: string;
  filename: string;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  error: ErrorInfo | null;
  report_url: string | null;
}

export interface ScreenshotReport {
  id: string;
  status: "completed";
  input: { type: "screenshot"; url: null; label: string };
  asset: ScreenshotAsset;
  analysis: DesignAnalysis;
  intelligence: DesignIntelligence | null;
  action_plan: ActionPlan | null;
  limitations: string[];
  generated_at: string;
}

/* ---- Phase 9 action plan (mirrors action_plan.py) ---- */

export type ActionAnalysisMethod = AnalysisMethod | "multi_page";
export type ActionPriority = "high" | "medium" | "low";
export type ActionEffort = "small" | "medium" | "large";
export type ActionInputType = "url" | "screenshot" | "project" | "multi_page";
export type VerificationMethod = "reanalysis" | "manual";

export interface ActionEvidence {
  finding_id: string;
  dimension: Dimension;
  title: string;
  observed: Record<string, unknown>;
  elements: string[];
  viewports: string[];
  analysis_method: ActionAnalysisMethod;
  page_url: string | null;
}

export interface ActionTask {
  id: string;
  title: string;
  dimension: Dimension;
  theme?: string | null;
  priority: ActionPriority;
  effort: ActionEffort;
  priority_reason: string;
  why_it_matters: string;
  evidence: ActionEvidence[];
  recommendation_ids: string[];
  affected_pages: string[];
  implementation_steps: string[];
  expected_outcome: string;
  acceptance_criteria: string[];
  dependencies: string[];
  limitations: string[];
  verification: VerificationMethod;
}

export interface ActionPlanSummary {
  total: number;
  by_priority: Record<string, number>;
  by_effort: Record<string, number>;
  start_here: string[];
  recommended_order: string[];
}

export interface ActionPlan {
  id: string;
  status: "completed";
  input_type: ActionInputType;
  tasks: ActionTask[];
  summary: ActionPlanSummary;
  limitations: string[];
  engine: { name: string; version: string; prompt_versions: Record<string, string> };
  generated_at: string;
}

/* ---- Phase 10 improvement report (mirrors improvement.py) ---- */

export type ImprovementMode = "conservative" | "ambitious";
export type PracticeType = "design_principle" | "engineering_recommendation";
export type VisualEvidenceKind = "page_capture" | "image" | "region";
export type VerificationState = "verified" | "partial" | "unverified" | "rejected";
export type ResearchSourceType =
  | "peer_reviewed"
  | "academic"
  | "usability_research"
  | "standard"
  | "design_guidance"
  | "organisation_report";
export type StudyDesign = "experiment" | "observational" | "review" | "standard" | "practice";
export type ClaimKind = "causal" | "associative" | "normative" | "practice";
export type EvidenceStrength = "strong" | "moderate" | "practice";
export type ResearchStance = "supports" | "contradicts" | "mixed";
export type PublicationPrecision = "year" | "full_date" | "unknown";

export interface PublicationInfo {
  year: number | null;
  full_date: string | null;
  precision: PublicationPrecision;
}

export interface ClaimLocator {
  page: string | null;
  section: string | null;
  figure: string | null;
  table: string | null;
  criterion: string | null;
}

export interface Methodology {
  design: string | null;
  sample: string | null;
  setting: string | null;
  task: string | null;
  measure: string | null;
}

export interface ResearchContext {
  population: string | null;
  device: string | null;
  domain: string | null;
  year: number | null;
}

export interface ResearchReference {
  source_id: string;
  claim_id: string;
  title: string;
  authors: string[];
  publisher: string;
  published: PublicationInfo;
  url: string | null;
  doi: string | null;
  citation: string | null;
  source_type: ResearchSourceType;
  study_design: StudyDesign;
  evidence_strength: EvidenceStrength;
  claim: string;
  claim_kind: ClaimKind;
  locator: ClaimLocator;
  methodology: Methodology | null;
  context: ResearchContext | null;
  limitations: string[];
  stance: ResearchStance;
  relevance: string | null;
  verification_state: VerificationState;
}

export interface UnverifiedReference {
  source_id: string;
  claim_id: string;
  title: string;
  citation: string;
  verification_state: "partial" | "unverified";
  reason: string;
}

export interface ResearchBasis {
  kind: "research_finding";
  reference: ResearchReference;
  note: string | null;
}

export interface StandardBasis {
  kind: "normative_standard";
  reference: ResearchReference;
  note: string | null;
}

export interface PracticeBasis {
  kind: "established_practice";
  practice_type: PracticeType;
  name: string;
  note: string;
  principle_id: string | null;
  limitations: string[];
}

export interface MeasurementBasis {
  kind: "direct_measurement";
  finding_ids: string[];
  summary: string;
  viewports: string[];
  analysis_method: ActionAnalysisMethod;
}

export type EvidenceBasis =
  | ResearchBasis
  | StandardBasis
  | PracticeBasis
  | MeasurementBasis;

export interface VisualEvidenceRef {
  kind: VisualEvidenceKind;
  label: string;
  url: string | null;
  finding_ids: string[];
  viewport: string | null;
}

export interface ImprovementSource {
  input_type: ActionInputType;
  job_id: string | null;
  job_ids: string[];
  label: string;
}

export interface ImprovementOpportunity {
  task_id: string;
  task_ids: string[];
  title: string;
  dimension: Dimension;
  priority: ActionPriority;
  why_it_matters: string;
  recommended_change: string | null;
  evidence_bases: EvidenceBasis[];
  recommendation_ids: string[];
  expected_outcome: string;
  acceptance_criteria: string[];
  verification: VerificationMethod;
  affected_pages: string[];
  limitations: string[];
  visual_evidence: VisualEvidenceRef[];
  anchor: string | null;
}

export interface ImprovementSummary {
  headline: string;
  task_count: number;
  opportunity_count: number;
  remaining_task_count: number;
  verified_reference_count: number;
  unverified_reference_count: number;
  default_selected_ids: string[];
}

export interface ImprovementSelection {
  mode: ImprovementMode;
  selected_task_ids: string[];
  conservative_default_ids: string[];
  ambitious_default_ids: string[];
  available_task_ids: string[];
  selected_task_count: number;
  total_task_count: number;
}

export interface ImprovementReport {
  id: string;
  status: "completed";
  input_type: ActionInputType;
  mode: ImprovementMode;
  source: ImprovementSource;
  summary: ImprovementSummary;
  selection: ImprovementSelection | null;
  opportunities: ImprovementOpportunity[];
  verified_references: ResearchReference[];
  unverified_references: UnverifiedReference[];
  action_plan: ActionPlan;
  intelligence: DesignIntelligence | null;
  context: WebsiteContext | null;
  visual_evidence: VisualEvidenceRef[];
  limitations: string[];
  engine: { name: string; version: string; prompt_versions: Record<string, string> };
  generated_at: string;
}

export interface ImprovementReportRequest {
  source: ImprovementSource;
  action_plan: ActionPlan;
  analysis?: DesignAnalysis | null;
  intelligence?: DesignIntelligence | null;
  page_labels?: string[];
  inspected_files?: string[];
}

export interface ImprovementPromptRequest {
  source: ImprovementSource;
  action_plan: ActionPlan;
  mode: ImprovementMode;
  selected_task_ids: string[];
  analysis?: DesignAnalysis | null;
  intelligence?: DesignIntelligence | null;
  page_labels?: string[];
  inspected_files?: string[];
  page_title?: string | null;
  page_description?: string | null;
}

export interface PromptTaskSummary {
  task_id: string;
  title: string;
  priority: ActionPriority;
  dimension: Dimension | null;
  theme: string | null;
  depends_on: string[];
}

export interface PromptSections {
  context: string;
  objective: string;
  repository_inspection: string;
  improvements: string;
  evidence: string;
  coordination: string;
  constraints: string;
  verification: string;
  final_report: string;
}

export interface ImprovementPrompt {
  id: string;
  mode: ImprovementMode;
  source: ImprovementSource;
  selected_task_ids: string[];
  included_tasks: PromptTaskSummary[];
  fingerprint: string;
  markdown: string;
  character_count: number;
  sections: PromptSections;
  verified_references: ResearchReference[];
  limitations: string[];
  truncated: boolean;
  engine: { name: string; version: string; prompt_versions: Record<string, string> };
  generated_at: string;
}

/* ---- Phase 3 design analysis (mirrors design_analysis.py) ---- */

export type Severity = "high" | "medium" | "low";
export type AnalysisMethod = "deterministic" | "heuristic" | "pixels" | "screenshot" | "source";
export type ModuleStatus = "complete" | "partial" | "unavailable";
export type Dimension =
  | "visual_identity"
  | "typography"
  | "layout"
  | "colour"
  | "components"
  | "imagery"
  | "content"
  | "responsiveness"
  | "accessibility";

export interface FindingEvidence {
  observed: Record<string, unknown>;
  elements: string[];
  viewports: string[];
}

export interface AnalysisFinding {
  id: string;
  dimension: Dimension;
  title: string;
  description: string;
  severity: Severity;
  confidence: number;
  analysis_method: AnalysisMethod;
  evidence: FindingEvidence;
  limitations: string | null;
}

export interface DimensionReport {
  dimension: Dimension;
  status: ModuleStatus;
  findings: AnalysisFinding[];
  checked: string[];
  unavailable: string[];
}

export interface AnalysisSummary {
  total: number;
  by_severity: Record<string, number>;
  by_dimension: Record<string, number>;
}

export interface DataQuality {
  viewports: string[];
  missing: string[];
  notes: string[];
}

export interface DesignAnalysis {
  id: string;
  status: "completed";
  input_type: "url" | "screenshot" | "project";
  project_type?: string | null;
  project_pages?: string[];
  action_prompts?: string[];
  dimensions: DimensionReport[];
  findings: AnalysisFinding[];
  summary: AnalysisSummary;
  data_quality: DataQuality;
  engine: { name: string; version: string; prompt_versions: Record<string, string> };
  generated_at: string;
}

/** A failed API call with the server's stable error code. */
export class ApiError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(code: string, status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

async function decode<T>(response: Response, method?: string): Promise<T> {
  const text = await response.text();
  let payload: unknown = null;
  if (text.length > 0) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = null;
    }
  }

  if (!response.ok) {
    const envelope = payload as { error?: ErrorInfo } | null;
    // A missing route during job creation means the configured API server is
    // stale or misrouted. It must not be presented as a job disappearing
    // after it was created.
    const routeMissing = response.status === 404 && method?.toUpperCase() === "POST";
    // The Next proxy returns a plain 5xx page when the API process is down.
    // A structured API 5xx keeps its own error envelope and message below.
    const serverUnavailable =
      !envelope?.error && response.status >= 500 && response.status <= 504;
    if (serverUnavailable) {
      throw new ApiError(
        "API_UNAVAILABLE",
        response.status,
        "The analysis server is unavailable. Start or restart the API and try again.",
      );
    }
    const code = routeMissing
      ? "API_ROUTE_NOT_FOUND"
      : (envelope?.error?.code ?? `HTTP_${response.status}`);
    throw new ApiError(
      code,
      response.status,
      routeMissing
        ? "The API server does not expose this analysis route. Stop the old API process and start Degeneric's API from the current project folder."
        : (envelope?.error?.message ?? "The request failed."),
    );
  }

  return payload as T;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      "NETWORK_ERROR",
      0,
      "Cannot reach the analysis server. Start the API and try again.",
    );
  }
  return decode<T>(response, init?.method);
}

/** Multipart upload: the browser sets the content type and boundary itself. */
async function upload<T>(path: string, body: FormData): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: "POST",
      body,
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      "NETWORK_ERROR",
      0,
      "Cannot reach the analysis server. Start the API and try again.",
    );
  }
  return decode<T>(response, "POST");
}

export function startIngestion(url: string): Promise<IngestionStatusResponse> {
  return request<IngestionStatusResponse>("/api/v1/ingestions", {
    method: "POST",
    body: JSON.stringify({ url }),
  });
}

export function startMultiAnalysis(urls: string[], signal?: AbortSignal): Promise<MultiPageResult> {
  return request<MultiPageResult>("/api/v1/multi-analysis", {
    method: "POST",
    body: JSON.stringify({ urls }),
    signal,
  });
}

export function startProject(file: File): Promise<IngestionStatusResponse> {
  const body = new FormData();
  body.append("file", file, file.name);
  return upload<IngestionStatusResponse>("/api/v1/ingestions/project", body);
}

export function getIngestionStatus(id: string): Promise<IngestionStatusResponse> {
  return request<IngestionStatusResponse>(`/api/v1/ingestions/${encodeURIComponent(id)}`);
}

export function getIngestionResult(id: string): Promise<IngestionResult> {
  return request<IngestionResult>(`/api/v1/ingestions/${encodeURIComponent(id)}/result`);
}

export function getAnalysis(id: string): Promise<DesignAnalysis> {
  return request<DesignAnalysis>(`/api/v1/ingestions/${encodeURIComponent(id)}/analysis`);
}

export function getIntelligence(id: string): Promise<DesignIntelligence> {
  return request<DesignIntelligence>(`/api/v1/ingestions/${encodeURIComponent(id)}/intelligence`);
}

export function startScreenshot(file: File): Promise<ScreenshotStatusResponse> {
  const body = new FormData();
  body.append("file", file, file.name);
  return upload<ScreenshotStatusResponse>("/api/v1/screenshots", body);
}

export function getScreenshotStatus(id: string): Promise<ScreenshotStatusResponse> {
  return request<ScreenshotStatusResponse>(`/api/v1/screenshots/${encodeURIComponent(id)}`);
}

export function getScreenshotReport(id: string): Promise<ScreenshotReport> {
  return request<ScreenshotReport>(`/api/v1/screenshots/${encodeURIComponent(id)}/report`);
}

export function getActionPlan(id: string): Promise<ActionPlan> {
  return request<ActionPlan>(`/api/v1/ingestions/${encodeURIComponent(id)}/action-plan`);
}

export function getScreenshotActionPlan(id: string): Promise<ActionPlan> {
  return request<ActionPlan>(`/api/v1/screenshots/${encodeURIComponent(id)}/action-plan`);
}

export function getImprovementReport(
  payload: ImprovementReportRequest,
): Promise<ImprovementReport> {
  return request<ImprovementReport>("/api/v1/improvement-report", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getImprovementPrompt(
  payload: ImprovementPromptRequest,
): Promise<ImprovementPrompt> {
  return request<ImprovementPrompt>("/api/v1/improvement-prompt", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

/** Turn an API-relative screenshot path into a full URL. */
export function artifactUrl(path: string | null | undefined): string | null {
  if (!path) return null;
  if (/^https?:\/\//i.test(path)) return path;
  return `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
}

/** Short message for a server error code. */
export function errorMessage(code: string, fallback?: string): string {
  switch (code) {
    case "NETWORK_ERROR":
      return "Cannot reach the analysis server. Start the API and try again.";
    case "API_UNAVAILABLE":
      return "The analysis server is unavailable. Start or restart the API and try again.";
    case "TARGET_BLOCKED":
      return "That address points to a private or internal network. Only public websites can be analysed.";
    case "UNSUPPORTED_INPUT":
      return "Only public http and https addresses on the standard ports are supported.";
    case "TARGET_UNREACHABLE":
      return "The site could not be reached. Check the address and try again.";
    case "TARGET_TIMEOUT":
      return "The site took too long to render. Try a lighter page.";
    case "RENDER_FAILED":
      return "The browser could not capture the page. Try again.";
    case "VALIDATION_FAILED":
      return "That address was rejected. Check it and try again.";
    case "NOT_FOUND":
      return "The analysis job was not found on the API server. The server may have restarted or routed this request to another process; start a new analysis.";
    case "API_ROUTE_NOT_FOUND":
      return "The API server does not have Degeneric's current analysis routes. Stop the old API process and restart the API from the Degeneric project folder.";
    case "INGESTION_NOT_READY":
      return "The capture is not ready yet.";
    case "INGESTION_FAILED":
      return "The capture failed.";
    case "TOO_MANY_REQUESTS":
      return "Too many requests. Wait a moment and try again.";
    case "REQUEST_TOO_LARGE":
      return "The upload is too large. Use a ZIP up to 20 MB or an image up to 5 MB.";
    case "UNSUPPORTED_IMAGE":
      return "That file is not a supported image. Use a PNG, JPEG or WebP screenshot.";
    case "IMAGE_INVALID":
      return "That image could not be read. It may be corrupt or too small.";
    case "IMAGE_TOO_LARGE":
      return "That image is too large. Use one up to 5 MB and 2560 by 6000 pixels.";
    case "SCREENSHOT_NOT_READY":
      return "The screenshot analysis is not ready yet.";
    case "SCREENSHOT_UNAVAILABLE":
      return "The screenshot could not be analysed. Try another image.";
    case "ANALYSIS_UNAVAILABLE":
      return "The design analysis could not be built for this capture.";
    case "INTELLIGENCE_UNAVAILABLE":
      return "The design recommendations could not be built for this capture.";
    case "PROMPT_TOO_LARGE":
      return "The selected tasks cannot fit in the 40,000-character prompt limit. Select fewer tasks and try again.";
    default:
      return fallback && fallback.length > 0 ? fallback : "Something went wrong. Try again.";
  }
}
