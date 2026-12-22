// @vitest-environment jsdom
import { createElement, useState } from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PathInput } from "./PathInput";

type Shell = { __TAURI_INTERNALS__?: { invoke: ReturnType<typeof vi.fn> } };
const shell = window as unknown as Shell;
function Form({ kind }: { kind: "folder" | "file" }) {
  const [v, setV] = useState("");
  return createElement(PathInput, { value: v, onChange: setV, kind, "aria-label": "yol" });
}
const value = () => (screen.getByLabelText("yol") as HTMLInputElement).value;
afterEach(() => { cleanup(); delete shell.__TAURI_INTERNALS__; });

describe("PathInput", () => {
  it("tarayıcıda yalnız alan; masaüstünde seçilen yol yazılır, vazgeçilirse alan değişmez", async () => {
    render(createElement(Form, { kind: "folder" }));
    expect(screen.queryByRole("button")).toBeNull();
    cleanup();
    const invoke = vi.fn().mockResolvedValueOnce("D:\\Kod alanı").mockResolvedValueOnce(null).mockRejectedValueOnce("secim_acilamadi");
    shell.__TAURI_INTERNALS__ = { invoke };
    render(createElement(Form, { kind: "folder" }));
    fireEvent.click(screen.getByRole("button", { name: "Klasör seç" }));
    await waitFor(() => expect(value()).toBe("D:\\Kod alanı"));
    expect(invoke).toHaveBeenCalledWith("yol_sec", { klasor: true });
    fireEvent.click(screen.getByRole("button"));
    await waitFor(() => expect(invoke).toHaveBeenCalledTimes(2));
    expect(value()).toBe("D:\\Kod alanı");
    fireEvent.click(screen.getByRole("button"));
    expect((await screen.findByRole("alert")).textContent).toContain("elle yaz");
  });

  it("dosya kipinde dosya istenir", async () => {
    const invoke = vi.fn().mockResolvedValue("C:\\a.json");
    shell.__TAURI_INTERNALS__ = { invoke };
    render(createElement(Form, { kind: "file" }));
    fireEvent.click(screen.getByRole("button", { name: "Dosya seç" }));
    await waitFor(() => expect(value()).toBe("C:\\a.json"));
    expect(invoke).toHaveBeenCalledWith("yol_sec", { klasor: false });
  });
});
