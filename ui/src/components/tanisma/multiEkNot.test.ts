// @vitest-environment jsdom
// Çoklu seçim sorusunun ek not alanı: kaydedilen değer kırpılsa da yazarken boşluk kaybolmamalı.
import { createElement, useState } from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MultiEkNot } from "./TanismaWizard";
import { formatMultiAnswer, parseMultiAnswer } from "./tanismaLogic";

const OPTS = ["Kod", "Tasarım"];

function Sarmal({ baslangic = "", onKayit }: { baslangic?: string; onKayit: (v: string) => void }) {
  const [value, setValue] = useState(baslangic);
  const parsed = parseMultiAnswer(value, OPTS);
  return createElement(MultiEkNot, {
    label: "Ek not",
    custom: parsed.custom,
    onCustomChange: (raw: string) => {
      const yeni = formatMultiAnswer(parsed.selected, raw);
      onKayit(yeni);
      setValue(yeni);
    },
  });
}

afterEach(() => cleanup());

describe("MultiEkNot", () => {
  it("kelimeler arasındaki boşluk yazarken silinmez", () => {
    const onKayit = vi.fn();
    render(createElement(Sarmal, { onKayit }));
    const input = screen.getByLabelText("Ek not") as HTMLInputElement;
    fireEvent.change(input, { target: { value: "merhaba " } });
    expect(input.value).toBe("merhaba ");
    fireEvent.change(input, { target: { value: "merhaba dünya" } });
    expect(input.value).toBe("merhaba dünya");
    expect(onKayit).toHaveBeenLastCalledWith("merhaba dünya");
  });

  it("seçili seçenekle birlikte kaydedilir ve dışarıdan gelen değeri gösterir", () => {
    const onKayit = vi.fn();
    render(createElement(Sarmal, { baslangic: "Kod · eski not", onKayit }));
    const input = screen.getByLabelText("Ek not") as HTMLInputElement;
    expect(input.value).toBe("eski not");
    fireEvent.change(input, { target: { value: "yeni not " } });
    expect(onKayit).toHaveBeenLastCalledWith("Kod · yeni not");
    expect(input.value).toBe("yeni not ");
  });
});
