import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { vi } from "vitest";
import type { Offering } from "@/api/types";
import { ToastProvider } from "@/components/ui/Toast";

export function renderWithProviders(ui: ReactElement, { route = "/", path = "*" }: { route?: string; path?: string } = {}) {
  return render(
    <MemoryRouter initialEntries={[route]}>
      <ToastProvider>
        <Routes><Route path={path} element={ui} /><Route path="*" element={<div>other page</div>} /></Routes>
      </ToastProvider>
    </MemoryRouter>,
  );
}

/** Builds a mocked axios-like api whose GET responses are looked up by URL prefix. */
export function mockApi(routes: Record<string, unknown>) {
  const find = (url: string) => {
    const key = Object.keys(routes).sort((a, b) => b.length - a.length).find((k) => url.startsWith(k));
    if (key === undefined) return Promise.reject(new Error(`unmocked GET ${url}`));
    return Promise.resolve({ data: routes[key] });
  };
  return {
    get: vi.fn((url: string) => find(url)),
    post: vi.fn(() => Promise.resolve({ data: {} })),
    put: vi.fn(() => Promise.resolve({ data: {} })),
    patch: vi.fn(() => Promise.resolve({ data: {} })),
    delete: vi.fn(() => Promise.resolve({ data: {} })),
  };
}

export const offering: Offering = {
  id: 7, course_id: 1, course_code: "DEMO261", course_title: "DevOps (demo)", course_type: "theory", department_id: 1, department_code: "MCA",
  program_id: 1, semester_id: 1, semester_label: "III Semester", semester_number: 3, academic_year_id: 1, academic_year: "2024-25", section: "A",
  batch_label: "2024 Batch", status: "active", see_mode: "co_wise", calculation_config_id: null, notes: null, faculty: [], student_count: 2, co_count: 2, can_edit: true,
};
