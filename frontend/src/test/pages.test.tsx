import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { mockApi, offering, renderWithProviders } from "./utils";

const h = vi.hoisted(() => ({
  api: null as unknown as ReturnType<typeof import("./utils").mockApi>,
  auth: { user: null as unknown, ready: true, login: vi.fn(), logout: vi.fn(), hasRole: (..._r: string[]): boolean => false },
  download: vi.fn(() => Promise.resolve("file.xlsx")),
}));

vi.mock("@/api/client", async (orig) => {
  const actual = await orig<typeof import("@/api/client")>();
  return { ...actual, api: new Proxy({}, { get: (_t, k) => (h.api as unknown as Record<string, unknown>)[k as string] }), downloadFile: h.download };
});
vi.mock("@/auth/AuthContext", async (orig) => {
  const actual = await orig<typeof import("@/auth/AuthContext")>();
  return { ...actual, useAuth: () => h.auth };
});

import { AppLayout } from "@/components/layout/AppLayout";
import { RequireAuth } from "@/auth/RequireAuth";
import { DashboardPage } from "@/pages/DashboardPage";
import { LoginPage } from "@/pages/LoginPage";
import { MarksTab } from "@/pages/offering/MarksTab";
import { ReportsTab } from "@/pages/offering/ReportsTab";
import { ImportWizard } from "@/components/ImportWizard";
import { CoursesPage } from "@/pages/CoursesPage";

const faculty = { id: 2, email: "f@x.org", full_name: "Dr. Test Faculty", role: "faculty", department_id: 1, is_active: true };
const admin = { ...faculty, id: 1, full_name: "Admin User", role: "admin" };
const as = (u: typeof faculty) => { h.auth.user = u; h.auth.hasRole = (...r: string[]) => r.includes(u.role); };

beforeEach(() => { h.api = mockApi({}); h.auth.login = vi.fn(); h.download.mockClear(); as(faculty); });

describe("Login", () => {
  it("validates input before calling the API", async () => {
    h.auth.user = null;
    const user = userEvent.setup();
    renderWithProviders(<LoginPage />);
    await user.click(screen.getByRole("button", { name: /sign in/i }));
    expect(screen.getByText("Enter a valid email address")).toBeInTheDocument();
    expect(screen.getByText("Password is required")).toBeInTheDocument();
    expect(h.auth.login).not.toHaveBeenCalled();
  });

  it("shows the server error on failed login", async () => {
    h.auth.user = null;
    h.auth.login = vi.fn().mockRejectedValue(Object.assign(new Error("401"), { isAxiosError: true, response: { status: 401, data: { detail: "Incorrect email or password" } } }));
    const user = userEvent.setup();
    renderWithProviders(<LoginPage />);
    await user.type(screen.getByLabelText("Email"), "a@b.org");
    await user.type(screen.getByLabelText("Password"), "wrong");
    await user.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByText("Incorrect email or password")).toBeInTheDocument();
    expect(h.auth.login).toHaveBeenCalledWith("a@b.org", "wrong");
  });
});

describe("Navigation and guards", () => {
  it("shows administration links only to admins", () => {
    renderWithProviders(<AppLayout />);
    expect(screen.getByRole("link", { name: /Courses/ })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Users/ })).not.toBeInTheDocument();
    as(admin);
    renderWithProviders(<AppLayout />);
    expect(screen.getByRole("link", { name: /Users/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Audit log/ })).toBeInTheDocument();
  });

  it("blocks pages for the wrong role", () => {
    renderWithProviders(<RequireAuth roles={["admin"]}><p>secret</p></RequireAuth>);
    expect(screen.getByText("Access restricted")).toBeInTheDocument();
    expect(screen.queryByText("secret")).not.toBeInTheDocument();
  });

  it("redirects anonymous users to login", () => {
    h.auth.user = null;
    renderWithProviders(<RequireAuth><p>secret</p></RequireAuth>, { route: "/", path: "/" });
    expect(screen.getByText("other page")).toBeInTheDocument();
  });
});

describe("Dashboard", () => {
  it("renders database figures and the provisional notice", async () => {
    h.api = mockApi({
      "/filters": { academic_years: [{ id: 1, label: "2024-25" }, { id: 2, label: "2023-24" }], semesters: [], departments: [], faculty: [], course_types: ["theory"], offerings: [] },
      "/dashboard": {
        stats: { courses: 3, students: 66, my_courses: 2, assessments_submitted: 8, assessments_pending: 1, incomplete_courses: 1, calculated_courses: 2, average_co_attainment: 76.04 },
        is_provisional: true, courses: [{ offering_id: 1, label: "TST261-A (2024-25)", code: "TST261", term: "2024-25, III Semester", title: "DevOps", average: 77.8, cos_met: 4, cos_total: 4, run_id: 2, is_provisional: true }],
        incomplete: [{ offering_id: 5, course_code: "TST2E1", course_title: "Cloud", section: "A", percent: 40, issues: ["SEE CO-wise data uploaded"] }],
        co_chart: [{ offering_id: 1, offering: "TST261-A (2024-25)", co: "CO1", attainment: 72.2, target: 50, met: true }], semester_chart: [], component_chart: [],
        po_chart: [], distribution: [], recent_reports: [],
      },
    });
    renderWithProviders(<DashboardPage />);
    expect(await screen.findByText("76.0%")).toBeInTheDocument();
    expect(screen.getByText("66")).toBeInTheDocument();
    expect(screen.getByText("Some results are provisional")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /TST2E1/ })).toHaveAttribute("href", "/courses/5");
    await userEvent.setup().selectOptions(screen.getByLabelText("Academic year"), "1");
    await waitFor(() => expect(h.api.get).toHaveBeenCalledWith("/dashboard?academic_year_id=1"));
  });
});

describe("Courses list", () => {
  it("lists offerings and filters by type", async () => {
    h.api = mockApi({ "/offerings": [offering, { ...offering, id: 8, course_code: "TST2E1", course_type: "elective" }] });
    const user = userEvent.setup();
    renderWithProviders(<CoursesPage />);
    expect(await screen.findByText("TST2E1")).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Filter by course type"), "elective");
    expect(screen.queryByText("TST261")).not.toBeInTheDocument();
  });
});

const assessment = {
  id: 11, offering_id: 7, name: "Test 1", component: "CIE", assessment_type: "test", max_marks: 15, assessment_date: null, include_in_attainment: true, order: 1,
  status: "draft", submitted_at: null, question_total: 15, validation: [],
  questions: [{ id: 101, label: "1a", max_marks: 5, order: 0, co_ids: [1], co_codes: ["CO1"] }, { id: 102, label: "2", max_marks: 10, order: 1, co_ids: [2], co_codes: ["CO2"] }],
  progress: { students: 2, present: 2, absent: 0, exempt: 0, entered_cells: 2, required_cells: 4, percent_complete: 50 },
};
const marks = { assessment, rows: [
  { student_id: 1, usn: "1TS24MC001", name: "Asha", eligibility: "eligible", attendance: "present", remark: null, marks: { "101": 4, "102": 8 }, total: 12, missing: false },
  { student_id: 2, usn: "1TS24MC002", name: "Ravi", eligibility: "eligible", attendance: "present", remark: null, marks: { "101": null, "102": null }, total: 0, missing: true },
] };

describe("Marks entry", () => {
  it("validates marks against question maximum and saves only changes", async () => {
    h.api = mockApi({ "/offerings/7/assessments": [assessment], "/assessments/11/marks": marks });
    const user = userEvent.setup();
    renderWithProviders(<MarksTab offering={offering} reloadOffering={vi.fn()} goTo={vi.fn()} assessmentId="11" />);
    const cell = await screen.findByLabelText("1TS24MC002 Q1a");
    await user.type(cell, "7");
    expect(cell).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText("1 invalid cells")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Save/ })).toBeDisabled();

    await user.clear(cell);
    await user.type(cell, "3");
    await user.selectOptions(screen.getByLabelText("Attendance of 1TS24MC001"), "absent");
    await user.click(screen.getByRole("button", { name: /^Save/ }));
    await waitFor(() => expect(h.api.put).toHaveBeenCalled());
    expect(h.api.put).toHaveBeenCalledWith("/assessments/11/marks", {
      marks: [{ student_id: 2, question_id: 101, marks: 3 }],
      attendance: [{ student_id: 1, status: "absent" }],
    });
  });

  it("is read-only once submitted", async () => {
    const sub = { ...assessment, status: "submitted" };
    h.api = mockApi({ "/offerings/7/assessments": [sub], "/assessments/11/marks": { ...marks, assessment: sub } });
    renderWithProviders(<MarksTab offering={offering} reloadOffering={vi.fn()} goTo={vi.fn()} assessmentId="11" />);
    expect(await screen.findByLabelText("1TS24MC001 Q1a")).toBeDisabled();
    expect(screen.queryByRole("button", { name: /^Save/ })).not.toBeInTheDocument();
  });
});

describe("Import wizard", () => {
  it("uploads, previews rows with errors and commits valid rows", async () => {
    const preview = {
      id: 3, kind: "see_co", offering_id: 7, assessment_id: null, filename: "see.csv", status: "preview", created_at: null, committed_at: null, created_by: "x",
      summary: { total: 2, valid: 1, warning: 0, error: 1 }, file_issues: [{ level: "info", message: "Values detected as percentages (0-100)." }],
      columns: { usn: "USN", "co:CO1": "CO1" }, headers: ["USN", "CO1"], sheets: ["CSV"], sheet: "CSV", options: {},
      rows: [{ row_number: 2, raw: { USN: "1TS24MC001", CO1: 80 }, usn: "1TS24MC001", name: null, status: "valid", messages: [], action: "import" },
        { row_number: 3, raw: { USN: "1ZZ", CO1: 80 }, usn: "1ZZ", name: null, status: "error", messages: ["Unknown USN: not in the student master list"], action: "import" }],
    };
    h.api = mockApi({});
    h.api.post.mockImplementation(((url: string) => Promise.resolve({ data: url.endsWith("/commit")
      ? { ...preview, status: "committed", summary: { ...preview.summary, imported_rows: 1, result: { students: 1 }, not_imported_rows: [{ row_number: 3, usn: "1ZZ", messages: ["Unknown USN"] }] } }
      : preview })) as never);
    const onCommitted = vi.fn();
    const user = userEvent.setup();
    renderWithProviders(<ImportWizard open onClose={vi.fn()} kind="see_co" offeringId={7} title="Upload SEE" onCommitted={onCommitted} />);
    const upload = screen.getByRole("button", { name: /Upload & preview/ });
    expect(upload).toBeDisabled();
    await user.upload(screen.getByTestId("import-file"), new File(["USN,CO1\n"], "see.csv", { type: "text/csv" }));
    await user.click(upload);
    expect(await screen.findByText("Unknown USN: not in the student master list")).toBeInTheDocument();
    expect(screen.getByText("Values detected as percentages (0-100).")).toBeInTheDocument();
    const fd = (h.api.post.mock.calls[0] as unknown[])[1] as FormData;
    expect(fd.get("kind")).toBe("see_co");
    expect(fd.get("offering_id")).toBe("7");
    await user.click(screen.getByRole("button", { name: /Import 1 valid row/ }));
    expect(await screen.findByText(/1 rows were not imported/)).toBeInTheDocument();
    expect(onCommitted).toHaveBeenCalled();
  });
});

describe("Reports", () => {
  it("lists generated reports and downloads one", async () => {
    h.api = mockApi({
      "/offerings/7/reports": [{ id: 4, offering_id: 7, run_id: 2, filename: "TST261_run2_PROVISIONAL.xlsx", size_bytes: 40960, sha256: "x", is_provisional: true, created_at: null, created_by: "Dr" }],
      "/offerings/7/runs": [{ id: 2, offering_id: 7, created_at: null, created_by: "Dr", config_id: 1, config_label: "Sample v1", config_status: "draft", is_provisional: true, engine_version: "1.0.0", input_fingerprint: "abc", course: null, warnings: [], co_summary: [] }],
    });
    const user = userEvent.setup();
    renderWithProviders(<ReportsTab offering={offering} reloadOffering={vi.fn()} goTo={vi.fn()} />);
    const row = (await screen.findByText("TST261_run2_PROVISIONAL.xlsx")).closest("tr")!;
    expect(within(row).getByText("Provisional")).toBeInTheDocument();
    await user.click(within(row).getByRole("button", { name: /Download TST261/ }));
    expect(h.download).toHaveBeenCalledWith("/reports/4/download", "TST261_run2_PROVISIONAL.xlsx");
    await user.click(screen.getByRole("button", { name: /Generate report from run #2/ }));
    expect(h.api.post).toHaveBeenCalledWith("/runs/2/report");
  });
});
