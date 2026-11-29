import { Navigate, Route, Routes } from "react-router-dom";
import { RequireAuth } from "@/auth/RequireAuth";
import { AppLayout } from "@/components/layout/AppLayout";
import { AuditPage, ImportsPage } from "@/pages/admin/AuditImportsPages";
import { CatalogPage } from "@/pages/admin/CatalogPage";
import { RulesPage } from "@/pages/admin/RulesPage";
import { SetupPage } from "@/pages/admin/SetupPage";
import { UsersPage } from "@/pages/admin/UsersPage";
import { CoursesPage } from "@/pages/CoursesPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { LoginPage } from "@/pages/LoginPage";
import { OfferingPage } from "@/pages/offering/OfferingPage";
import { ReportsPage } from "@/pages/ReportsPage";
import { StudentsPage } from "@/pages/StudentsPage";

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireAuth><AppLayout /></RequireAuth>}>
        <Route index element={<DashboardPage />} />
        <Route path="courses" element={<CoursesPage />} />
        <Route path="courses/:id" element={<OfferingPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="students" element={<RequireAuth roles={["admin", "coordinator"]}><StudentsPage /></RequireAuth>} />
        <Route path="admin/setup" element={<RequireAuth roles={["admin"]}><SetupPage /></RequireAuth>} />
        <Route path="admin/catalog" element={<RequireAuth roles={["admin"]}><CatalogPage /></RequireAuth>} />
        <Route path="admin/users" element={<RequireAuth roles={["admin"]}><UsersPage /></RequireAuth>} />
        <Route path="admin/rules" element={<RequireAuth roles={["admin", "coordinator"]}><RulesPage /></RequireAuth>} />
        <Route path="admin/imports" element={<RequireAuth roles={["admin"]}><ImportsPage /></RequireAuth>} />
        <Route path="admin/audit" element={<RequireAuth roles={["admin"]}><AuditPage /></RequireAuth>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
