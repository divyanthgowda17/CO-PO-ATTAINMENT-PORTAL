import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { apiError } from "@/api/client";
import { SheetPreview } from "@/components/SheetPreview";
import { DataTable } from "@/components/ui/DataTable";

const rows = Array.from({ length: 23 }, (_, i) => ({ id: i + 1, usn: `1DM24MC${String(i + 1).padStart(3, "0")}`, score: (i * 37) % 100 }));
const cols = [{ key: "usn", header: "USN" }, { key: "score", header: "Score" }];

describe("DataTable", () => {
  it("paginates, searches and sorts", async () => {
    const user = userEvent.setup();
    render(<DataTable rows={rows} columns={cols} rowKey={(r) => r.id} pageSize={10} />);
    expect(screen.getAllByRole("row")).toHaveLength(11); // header + 10
    expect(screen.getByText(/1–10 of 23/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Next page" }));
    expect(screen.getByText("1DM24MC011")).toBeInTheDocument();

    await user.type(screen.getByRole("textbox", { name: "Search table" }), "MC02");
    expect(screen.getAllByRole("row")).toHaveLength(5); // 020-023 + header

    await user.clear(screen.getByRole("textbox", { name: "Search table" }));
    await user.click(screen.getByRole("button", { name: /Score/ }));
    const first = screen.getAllByRole("row")[1];
    expect(within(first).getByText("0")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Score/ }));
    expect(within(screen.getAllByRole("row")[1]).getByText("96")).toBeInTheDocument();
  });

  it("shows an empty message", () => {
    render(<DataTable rows={[]} columns={cols} rowKey={() => 1} empty="Nothing here" />);
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
  });
});

describe("apiError", () => {
  it("normalises structured FastAPI errors", () => {
    const err = Object.assign(new Error("x"), {
      isAxiosError: true,
      response: { status: 422, data: { detail: { message: "2 entries are invalid", errors: [{ usn: "U1", question: "1a", error: "Marks 6 outside 0-5" }, "plain"] } } },
    });
    const info = apiError(err);
    expect(info.message).toBe("2 entries are invalid");
    expect(info.errors).toEqual(["U1 · Q1a · Marks 6 outside 0-5", "plain"]);
    expect(info.status).toBe(422);
  });
  it("handles network failures", () => {
    expect(apiError(Object.assign(new Error("Network"), { isAxiosError: true })).message).toMatch(/Cannot reach the server/);
  });
});

describe("SheetPreview", () => {
  it("renders sheets with merged cells and switches tabs", async () => {
    const user = userEvent.setup();
    render(<SheetPreview sheets={[
      { name: "1. Course Details", rows: [["Title", null, null], ["CO1", 0.5, "YES"]], merged: ["A1:C1"], total_rows: 2, total_cols: 3 },
      { name: "2. Student List", rows: [["Sl.No.", "USN"], [1, "1DM24MC001"]], merged: [], total_rows: 2, total_cols: 2 },
    ]} />);
    expect(screen.getByText("Title").closest("td")).toHaveAttribute("colspan", "3");
    expect(screen.getByText("YES")).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "2. Student List" }));
    expect(screen.getByText("1DM24MC001")).toBeInTheDocument();
  });
});
