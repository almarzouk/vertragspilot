// Generated from the API's OpenAPI schema by api/app/gen_types.py. Do not edit by hand.

export interface AccuracyRow {
  key: string;
  total: number;
  confirmed: number;
  corrected: number;
  rejected: number;
  accuracy: number | null;
}

export interface ActionOut {
  step: number;
  action: string;
  comment: string;
  actor_name: string | null;
  on_behalf_of_name: string | null;
  created_at: string;
}

export interface AmendmentOut {
  id: string;
  title: string;
  effective_on: string | null;
  summary: string;
  file_id: string | null;
  created_at: string;
}

export interface AnswerOut {
  session_id: string | null;
  message_id: string | null;
  answer: string;
  grounded: boolean;
  provider: string;
  citations: SearchCitationOut[];
}

export interface ApprovalSummary {
  id: string;
  status: string;
  workflow_name: string;
  current_step: number;
  step_count: number;
  current_step_name: string | null;
}

export interface AskIn {
  question: string;
  contract_id?: string | null;
  session_id?: string | null;
}

export interface AuditOut {
  id: string;
  created_at: string;
  action: string;
  entity: string;
  entity_id: string | null;
  actor_name: string | null;
  data: Record<string, unknown>;
  ip: string;
}

export interface Body_add_amendment_api_v1_contracts__contract_id__amendments_post {
  title: string;
  effective_on?: string | null;
  summary?: string;
  file?: string | null;
}

export interface Body_upload_new_api_v1_contracts_upload_post {
  file: string;
  title: string;
  type_id: string;
  department_id?: string | null;
  counterparty_id?: string | null;
}

export interface Body_upload_version_api_v1_contracts__contract_id__versions_post {
  file: string;
  note?: string;
}

export interface Bucket {
  key: string;
  label: string;
  count: number;
  value_cents: number;
}

export interface ClauseIn {
  key: string;
  title: string;
  category?: string;
  body: string;
}

export interface ClauseOut {
  id: string;
  key: string;
  title: string;
  category: string;
  current_version: number;
  current_body: string;
  updated_at: string;
  versions?: ClauseVersionOut[];
  used_in?: string[];
}

export interface ClauseVersionIn {
  body: string;
  note?: string;
}

export interface ClauseVersionOut {
  id: string;
  version: number;
  body: string;
  status: string;
  note: string;
  created_at: string;
}

export interface CommentIn {
  body: string;
}

export interface CommentOut {
  id: string;
  body: string;
  author_name: string;
  external: boolean;
  created_at: string;
}

export interface ConfirmIn {
  value?: string | null;
}

export interface ConfirmationOut {
  action: string;
  suggested_value: string | null;
  confirmed_value: string | null;
  user_name: string | null;
  created_at: string;
}

export interface ContactIO {
  id?: string | null;
  name: string;
  role?: string;
  email?: string | null;
  phone?: string;
}

export interface ContractDetail {
  id: string;
  reference: string;
  title: string;
  status: string;
  type_id: string;
  type_name?: string;
  department_id: string | null;
  department_name?: string | null;
  owner_id: string | null;
  owner_name?: string | null;
  counterparty_id: string | null;
  counterparty_name?: string | null;
  value_cents: number | null;
  value_period: string;
  start_date: string | null;
  end_date: string | null;
  notice_period: string | null;
  auto_renewal_months: number | null;
  next_deadline?: string | null;
  open_risks?: number;
  max_risk?: string | null;
  updated_at: string;
  description: string;
  cost_center: string;
  currency: string;
  governing_law: string | null;
  jurisdiction: string | null;
  signed_on: string | null;
  created_at: string;
  can_edit?: boolean;
  current_version?: VersionOut | null;
  job?: JobOut | null;
  fields_pending?: number;
  approval?: ApprovalSummary | null;
  deadline?: DeadlineSummary | null;
  type_requires_dpa?: boolean;
}

export interface ContractIn {
  title: string;
  type_id: string;
  department_id?: string | null;
  owner_id?: string | null;
  counterparty_id?: string | null;
  description?: string;
  cost_center?: string;
  value_cents?: number | null;
  value_period?: string;
}

export interface ContractListItem {
  id: string;
  reference: string;
  title: string;
  status: string;
  type_id: string;
  type_name?: string;
  department_id: string | null;
  department_name?: string | null;
  owner_id: string | null;
  owner_name?: string | null;
  counterparty_id: string | null;
  counterparty_name?: string | null;
  value_cents: number | null;
  value_period: string;
  start_date: string | null;
  end_date: string | null;
  notice_period: string | null;
  auto_renewal_months: number | null;
  next_deadline?: string | null;
  open_risks?: number;
  max_risk?: string | null;
  updated_at: string;
}

export interface ContractPatch {
  title?: string | null;
  type_id?: string | null;
  department_id?: string | null;
  owner_id?: string | null;
  counterparty_id?: string | null;
  description?: string | null;
  cost_center?: string | null;
  value_cents?: number | null;
  value_period?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  notice_period?: string | null;
  auto_renewal_months?: number | null;
  governing_law?: string | null;
  jurisdiction?: string | null;
  signed_on?: string | null;
}

export interface CounterpartyDetail {
  name: string;
  kind?: string;
  street?: string;
  postal_code?: string;
  city?: string;
  country?: string;
  vat_id?: string;
  notes?: string;
  id: string;
  created_at: string;
  contract_count?: number;
  total_value_cents?: number;
  contacts?: ContactIO[];
  contracts?: ContractListItem[];
}

export interface CounterpartyIn {
  name: string;
  kind?: string;
  street?: string;
  postal_code?: string;
  city?: string;
  country?: string;
  vat_id?: string;
  notes?: string;
}

export interface CounterpartyOut {
  name: string;
  kind?: string;
  street?: string;
  postal_code?: string;
  city?: string;
  country?: string;
  vat_id?: string;
  notes?: string;
  id: string;
  created_at: string;
  contract_count?: number;
  total_value_cents?: number;
}

export interface Dashboard {
  active_contracts: number;
  total_contracts: number;
  yearly_value_cents: number;
  deadlines_30: number;
  deadlines_90: number;
  escalated: number;
  open_high_risks: number;
  open_risks: number;
  my_approvals: number;
  my_reviews: number;
  obligations_due_30: number;
  upcoming: DeadlineOut[];
  by_type: Bucket[];
  by_status: Bucket[];
}

export interface DeadlineOut {
  id: string;
  contract_id: string;
  contract_title: string;
  contract_reference: string;
  counterparty_name: string | null;
  department_name: string | null;
  owner_name: string | null;
  kind: string;
  term_end: string;
  due_on: string;
  send_by: string;
  status: string;
  days_left: number;
  explanation: string;
  notice_period: string | null;
  notice_label: string | null;
  auto_renewal_months: number | null;
  escalated: boolean;
  decision?: string | null;
  decided_by_name?: string | null;
  letter_document_id?: string | null;
}

export interface DeadlineSummary {
  id: string;
  kind: string;
  term_end: string;
  due_on: string;
  send_by: string;
  status: string;
  explanation: string;
  days_left: number;
}

export interface DelegationIn {
  user_id?: string | null;
  substitute_id: string;
  starts_on: string;
  ends_on: string;
  reason?: string;
}

export interface DelegationOut {
  id: string;
  user_id: string;
  user_name: string;
  substitute_id: string;
  substitute_name: string;
  starts_on: string;
  ends_on: string;
  reason: string;
}

export interface DepartmentIn {
  name: string;
  cost_center?: string;
}

export interface DepartmentOut {
  id: string;
  name: string;
  cost_center: string;
  user_count?: number;
  contract_count?: number;
}

export interface DocumentOut {
  id: string;
  title: string;
  template_id: string | null;
  template_name: string | null;
  contract_id: string | null;
  created_at: string;
  created_by_name: string | null;
  body?: string | null;
  values?: Record<string, unknown>;
}

export interface ExtractionOut {
  contract_id: string;
  version_id: string | null;
  version_no: number | null;
  text_quality: string | null;
  job: JobState | null;
  pages: PageOut[];
  fields: FieldOut[];
  pending: number;
  can_edit: boolean;
}

export interface FieldOut {
  id: string;
  key: string;
  suggested_value: string | null;
  confidence: number;
  status: string;
  confirmed_value: string | null;
  citations: ExtractionCitationOut[];
}

export interface FindingOut {
  id: string;
  contract_id: string;
  contract_title: string;
  contract_reference: string;
  rule_name: string | null;
  severity: string;
  message: string;
  quote: string;
  page_no: number | null;
  status: string;
  resolution_note: string;
  resolved_by_name: string | null;
  created_at: string;
}

export interface FindingUpdate {
  status: "accepted" | "resolved" | "open";
  note?: string;
}

export interface GenerateIn {
  values: Record<string, unknown>;
  title: string;
  contract_id?: string | null;
  create_contract?: boolean;
  department_id?: string | null;
}

export interface HTTPValidationError {
  detail?: ValidationError[];
}

export interface JobOut {
  id: string;
  status: string;
  stage: string;
  error: string;
  provider: string;
  created_at: string;
  finished_at: string | null;
}

export interface JobState {
  id: string;
  status: string;
  stage: string;
  error: string;
  provider: string;
  created_at: string;
}

export interface LocaleIn {
  locale: "de" | "en";
}

export interface LoginIn {
  email: string;
  password: string;
}

export interface MeOut {
  id: string;
  email: string;
  name: string;
  role: string;
  locale: string;
  is_demo: boolean;
  department_id: string | null;
  department_name: string | null;
  tenant: TenantOut;
}

export interface MessageOut {
  id: string;
  role: "user" | "assistant";
  content: string;
  grounded: boolean;
  created_at: string;
  citations: SearchCitationOut[];
}

export interface NotificationList {
  items: NotificationOut[];
  unread: number;
}

export interface NotificationOut {
  id: string;
  kind: string;
  title: string;
  body: string;
  link: string;
  read_at: string | null;
  created_at: string;
}

export interface ObligationIn {
  contract_id: string;
  title: string;
  description?: string;
  recurrence?: "once" | "monthly" | "quarterly" | "yearly";
  first_due_on: string;
  responsible_id?: string | null;
  quote?: string;
  page_no?: number | null;
}

export interface ObligationOut {
  id: string;
  contract_id: string;
  contract_title: string;
  title: string;
  description: string;
  recurrence: string;
  first_due_on: string;
  responsible_id: string | null;
  responsible_name: string | null;
  source: string;
  quote: string;
  page_no: number | null;
  next_due_on: string | null;
  open_tasks: number;
}

export interface PageOut {
  page_no: number;
  text: string;
}

export interface Page_AuditOut_ {
  items: AuditOut[];
  total: number;
  page: number;
  page_size: number;
}

export interface Page_ContractListItem_ {
  items: ContractListItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface Page_CounterpartyOut_ {
  items: CounterpartyOut[];
  total: number;
  page: number;
  page_size: number;
}

export interface Page_UserOut_ {
  items: UserOut[];
  total: number;
  page: number;
  page_size: number;
}

export interface PasswordIn {
  current_password: string;
  new_password: string;
}

export interface PermissionIn {
  user_id: string;
  can_edit?: boolean;
}

export interface PermissionOut {
  id: string;
  user_id: string;
  user_name: string;
  can_edit: boolean;
  created_at: string;
}

export interface RenewalRow {
  contract: ContractListItem;
  renewal_months: number;
  term_end: string | null;
  send_by: string | null;
  status: string;
}

export interface RequestOut {
  id: string;
  contract_id: string;
  contract_title: string;
  contract_reference: string;
  value_cents: number | null;
  value_period: string;
  status: string;
  workflow_name: string;
  current_step: number;
  message: string;
  requested_by_name: string | null;
  created_at: string;
  decided_at: string | null;
  steps: StepOut[];
  actions?: ActionOut[];
  can_act?: boolean;
  on_behalf_of_name?: string | null;
  open_risks?: number;
}

export interface RescanOut {
  contracts: number;
  findings: number;
}

export interface RetentionRow {
  contract_id: string;
  reference: string;
  title: string;
  type_name: string;
  end_date: string;
  retention_years: number;
  delete_after: string;
}

export interface RoleOut {
  key: string;
  label_de: string;
  label_en: string;
}

export interface RuleIn {
  name: string;
  kind: "auto_renewal_max" | "pattern" | "foreign_law" | "missing_dpa";
  params?: Record<string, unknown>;
  severity?: "low" | "medium" | "high";
  message: string;
  contract_type_ids?: string[];
  is_active?: boolean;
}

export interface RuleOut {
  id: string;
  name: string;
  kind: string;
  params: Record<string, unknown>;
  severity: string;
  message: string;
  contract_type_ids: string[];
  is_active: boolean;
  created_at: string;
  open_findings?: number;
}

export interface SearchHit {
  contract_id: string;
  contract_title: string;
  contract_reference: string;
  status: string;
  page_no: number;
  snippet: string;
  score: number;
}

export interface SessionOut {
  id: string;
  title: string;
  contract_id: string | null;
  created_at: string;
}

export interface SettingsIO {
  ai_enabled: boolean;
  ai_monthly_budget_cents: number;
  reminder_days: number[];
  escalation_days: number;
}

export interface ShareLinkIn {
  label?: string;
  valid_days?: number;
}

export interface ShareLinkOut {
  id: string;
  label: string;
  expires_at: string;
  revoked_at: string | null;
  view_count: number;
  created_at: string;
  url?: string | null;
}

export interface SharedComment {
  author: string;
  body: string;
  created_at: string;
}

export interface SharedCommentIn {
  name: string;
  body: string;
}

export interface SharedOut {
  company: string;
  title: string;
  reference: string;
  type_name: string;
  start_date: string | null;
  end_date: string | null;
  expires_at: string;
  comments: SharedComment[];
}

export interface StepIO {
  position: number;
  name: string;
  approver_role?: "legal" | "owner" | "approver" | "management" | "admin" | null;
  approver_user_id?: string | null;
}

export interface StepOut {
  position: number;
  name: string;
  approver_role: string | null;
  approver_name: string | null;
  state: "done" | "current" | "waiting" | "rejected";
}

export interface SubmitIn {
  message?: string;
}

export interface TaskDoneIn {
  note?: string;
}

export interface TaskOut {
  id: string;
  obligation_id: string;
  obligation_title: string;
  contract_id: string;
  contract_title: string;
  responsible_name: string | null;
  due_on: string;
  status: string;
  done_at: string | null;
  note: string;
  days_left: number;
}

export interface TemplateIn {
  key: string;
  name: string;
  kind?: string;
  contract_type_id?: string | null;
  description?: string;
  body: string;
  variables?: VariableIO[];
  is_active?: boolean;
}

export interface TemplateOut {
  id: string;
  key: string;
  name: string;
  kind: string;
  contract_type_id: string | null;
  description: string;
  is_active: boolean;
  created_at: string;
  variables?: VariableIO[];
  body?: string | null;
  clause_keys?: string[];
}

export interface TenantOut {
  id: string;
  name: string;
  slug: string;
}

export interface TimelineItem {
  at: string;
  action: string;
  actor_name: string | null;
  data: Record<string, unknown>;
}

export interface TypeOut {
  id: string;
  key: string;
  name_de: string;
  name_en: string;
  requires_dpa: boolean;
  retention_years: number;
}

export interface TypeUpdate {
  name_de: string;
  name_en: string;
  requires_dpa: boolean;
  retention_years: number;
}

export interface UsageDay {
  day: string;
  purpose: string;
  calls: number;
  cost_cents: number;
}

export interface UsageOut {
  provider: string;
  daily_budget_cents: number;
  monthly_budget_cents: number;
  spent_today_cents: number;
  spent_month_cents: number;
  days: UsageDay[];
}

export interface UserBrief {
  id: string;
  name: string;
  role: string;
  department_id: string | null;
}

export interface UserCreated {
  id: string;
  email: string;
  name: string;
  role: string;
  department_id: string | null;
  department_name: string | null;
  is_active: boolean;
  is_demo: boolean;
  last_login_at: string | null;
  anonymized_at: string | null;
  created_at: string;
  initial_password: string;
}

export interface UserIn {
  email: string;
  name: string;
  role: "legal" | "owner" | "approver" | "management" | "admin";
  department_id?: string | null;
}

export interface UserOut {
  id: string;
  email: string;
  name: string;
  role: string;
  department_id: string | null;
  department_name: string | null;
  is_active: boolean;
  is_demo: boolean;
  last_login_at: string | null;
  anonymized_at: string | null;
  created_at: string;
}

export interface UserPatch {
  name?: string | null;
  role?: "legal" | "owner" | "approver" | "management" | "admin" | null;
  department_id?: string | null;
  is_active?: boolean | null;
}

export interface ValidationError {
  loc: (string | number)[];
  msg: string;
  type: string;
  input?: unknown;
  ctx?: Record<string, unknown>;
}

export interface VariableIO {
  name: string;
  label: string;
  var_type?: string;
  required?: boolean;
  position?: number;
}

export interface VersionOut {
  id: string;
  version_no: number;
  note: string;
  page_count: number;
  text_quality: string;
  created_at: string;
  file_id: string;
  filename?: string;
  size_bytes?: number;
  created_by_name?: string | null;
}

export interface WorkflowIn {
  name: string;
  contract_type_id?: string | null;
  department_id?: string | null;
  min_value_cents?: number;
  priority?: number;
  is_active?: boolean;
  steps: StepIO[];
}

export interface WorkflowOut {
  name: string;
  contract_type_id?: string | null;
  department_id?: string | null;
  min_value_cents?: number;
  priority?: number;
  is_active?: boolean;
  steps: StepIO[];
  id: string;
  contract_type_name?: string | null;
  department_name?: string | null;
}

export interface ApprovalsDecisionIn {
  comment?: string;
}

export interface DeadlinesDecisionIn {
  decision: "terminate" | "renew";
  comment?: string;
  generate_letter?: boolean;
}

export interface ExtractionCitationOut {
  page_no: number;
  quote: string;
  start_offset: number;
}

export interface SearchCitationOut {
  n: number;
  contract_id: string;
  contract_title: string;
  page_no: number;
  quote: string;
}
