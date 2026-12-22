export type Role = "admin" | "faculty" | "coordinator";
export type CourseType = "theory" | "theory_lab" | "lab" | "elective";

export interface User { id: number; email: string; full_name: string; role: Role; department_id: number | null; is_active: boolean; last_login_at?: string | null }
export interface Department { id: number; code: string; name: string }
export interface Program { id: number; code: string; name: string; department_id: number }
export interface AcademicYear { id: number; label: string; start_date: string | null; end_date: string | null; is_current: boolean }
export interface Semester { id: number; academic_year_id: number; number: number; label: string; academic_year_label?: string }
export interface Course { id: number; code: string; title: string; course_type: CourseType; credits: number | null; department_id: number; program_id: number }
export interface Assignment { id: number; user_id: number; role: string; user_name: string; user_email: string }

export interface Offering {
  id: number; course_id: number; course_code: string; course_title: string; course_type: CourseType;
  department_id: number; department_code: string; program_id: number; semester_id: number; semester_label: string;
  semester_number: number; academic_year_id: number; academic_year: string; section: string; batch_label: string | null;
  status: "active" | "closed"; see_mode: "co_wise" | "question_wise"; calculation_config_id: number | null; notes: string | null;
  faculty: Assignment[]; student_count: number; co_count: number; can_edit: boolean;
}

export interface Student { id: number; usn: string; full_name: string; program_id: number; batch_year: number | null; current_semester: number | null; section: string | null; academic_year_id: number | null; email: string | null; is_active: boolean }
export interface Enrolment { id: number; student_id: number; usn: string; full_name: string; registration_type: string; eligibility: "eligible" | "nsar" | "nssr" | "withdrawn" }

export interface CO {
  id: number; offering_id: number; code: string; description: string; order: number; syllabus_weight: number | null;
  student_threshold: number | null; target_fraction: number | null; adjusted_target_fraction: number | null;
  cie_max_marks: number | null;
}
export interface PO { id: number; program_id: number; code: string; title: string; description: string | null; kind: "PO" | "PSO"; order: number }
export interface Matrix {
  cos: { id: number; code: string; description: string }[]; pos: { id: number; code: string; title: string; kind: string }[];
  cells: { co_id: number; po_id: number; level: number }[]; allowed_levels: number[]; config_label: string; warnings: string[];
}

export interface Question { id: number; label: string; max_marks: number; order: number; co_ids: number[]; co_codes: string[]; co_shares?: number[] | null }
export interface Assessment {
  id: number; offering_id: number; name: string; component: "CIE" | "SEE"; assessment_type: string; max_marks: number;
  assessment_date: string | null; include_in_attainment: boolean; order: number; scale_factor?: number; best_of_group?: string | null; best_of_count?: number | null; status: "draft" | "submitted";
  submitted_at: string | null; questions: Question[]; question_total: number; validation: string[];
  progress: { students: number; present: number; absent: number; exempt: number; entered_cells: number; required_cells: number; percent_complete: number };
}
export interface MarksRow {
  student_id: number; usn: string; name: string; eligibility: string; attendance: "present" | "absent" | "exempt";
  remark: string | null; marks: Record<string, number | null>; total: number | null; missing: boolean;
}

export interface ReadinessCheck { key: string; ok: boolean; label: string; detail: string; level: "ok" | "warning" | "error" }
export interface Readiness { checks: ReadinessCheck[]; errors: number; warnings: number; can_calculate: boolean; complete: boolean; percent: number }

export interface ComponentValue { state: "value" | "missing" | "excluded" | "unavailable"; percent: number | null; weighted: number | null; detail: string }
export interface StudentCo { components: Record<"cie" | "see" | "ces", ComponentValue>; score: number | null; attained: boolean | null; status: "attained" | "not_attained" | "incomplete"; issues: string[] }
export interface StudentResult { student_id: number; usn: string; name: string; eligibility: string; cos: Record<string, StudentCo> }
export interface CoSummary {
  co_id: number; code: string; threshold: number; max_points: number; components_available: Record<"cie" | "see" | "ces", boolean>;
  cie_max_marks: number | null; cohort_size: number; complete: number; incomplete: number; attained: number; denominator: number;
  attainment_percent: number | null; target_percent: number | null; target_basis: string; target_met: boolean | null;
  attainment_level: number | null; average_score: number | null; component_averages: Record<"cie" | "see" | "ces", number | null>;
  explanation: string[];
}
export interface PoResult {
  po_id: number; code: string; title: string; value: number | null; status: "calculated" | "no_data" | "not_mapped"; level_sum: number;
  breakdown: { co: string; level: number; co_value: number | null; contribution: number | null }[]; explanation: string;
}
export interface RunSummary {
  id: number; offering_id: number; created_at: string | null; created_by: string | null; config_id: number | null;
  config_label: string; config_status: string; is_provisional: boolean; engine_version: string; input_fingerprint: string;
  course: { average_attainment_percent: number | null; cos_met: number; cos_total: number; cohort_size: number; weights: Record<string, number>; excluded_students: { usn: string; name: string; eligibility: string }[] };
  warnings: string[]; co_summary: { code: string; attainment_percent: number | null; target_percent: number | null; target_met: boolean | null }[];
}
export interface RunDetail extends RunSummary {
  results: { students: StudentResult[]; cos: CoSummary[]; course: RunSummary["course"]; warnings: string[];
    po: { method: string; co_value: string; is_provisional: boolean; label: string; pos: PoResult[]; warnings: string[] } };
  config_snapshot: CalcParams;
}

export interface CalcParams {
  weights: { cie: number; see: number; ces: number };
  weights_by_course_type: Record<string, { cie: number; see: number; ces: number }>;
  default_student_threshold: number;
  cie: { aggregation: string; multi_co_policy: string; absent_policy: string; missing_mark_policy: string; include_draft_assessments: boolean };
  see: { absent_policy: string };
  ces: { normalization: string; non_respondent_policy: string };
  unavailable_component_policy: string; excluded_eligibility: string[]; denominator_policy: string; target_basis: string;
  attainment_levels: { level: number; min_percent: number }[]; rounding_decimals: number;
  po: { method: string; co_value: string; allowed_levels: number[]; method_approved: boolean };
}
export interface CalcConfig { id: number; name: string; version: number; status: "draft" | "approved" | "archived"; is_default: boolean; params: CalcParams; notes: string | null; created_at: string | null; approved_at: string | null; in_use: boolean }

export interface SheetPreview { name: string; rows: (string | number | null)[][]; merged: string[]; total_rows: number; total_cols: number; truncated?: boolean }
export interface Report { id: number; offering_id: number; run_id: number; filename: string; size_bytes: number; sha256: string; is_provisional: boolean; created_at: string | null; created_by: string | null; preview?: { sheets: SheetPreview[] }; course_code?: string; course_title?: string; section?: string }

export interface ImportRow { row_number: number; raw: Record<string, string | number | null>; usn: string; name: string | null; status: "valid" | "warning" | "error"; messages: string[]; action: string; corrected?: boolean }
export interface ImportIssue { level: "info" | "warning" | "error"; message: string }
export interface ImportBatch {
  id: number; kind: string; offering_id: number | null; assessment_id: number | null; filename: string;
  status: "preview" | "committed" | "cancelled"; created_at: string | null; committed_at: string | null; created_by: string | null;
  summary: { total?: number; valid?: number; warning?: number; error?: number; skip?: number; file_errors?: number; imported_rows?: number;
    not_imported_rows?: { row_number: number; usn: string; messages: string[] }[]; result?: Record<string, number>; skipped_rows?: { row_number: number; reason: string }[] };
  file_issues: ImportIssue[]; columns: Record<string, string | null>; headers: string[]; sheets: string[]; sheet: string | null;
  options: Record<string, unknown>; rows?: ImportRow[];
}

export interface AuditEntry { id: number; created_at: string | null; user: string | null; user_email: string | null; action: string; entity_type: string | null; entity_id: number | null; offering_id: number | null; details: Record<string, unknown>; ip_address: string | null }
export interface Paged<T> { total: number; page: number; page_size: number; items: T[] }
