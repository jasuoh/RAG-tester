import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { Findings } from "../src/components/Findings";

const finding = (input: object) => ({
  problem: "ValueError in a.py, line 3", times: 2, command: ["uv", "run"], output: "Traceback",
  input: { kind: "dataset", argv: [], name: "", content_base64: "", ...input },
});
const show = (input: object) => render(<Findings check={{ details: { findings: [finding(input)] } } as never} />);

test("shows the exact input as text", () => {
  show({ content_base64: btoa(String.fromCharCode(...new TextEncoder().encode('{"ü": 1}'))) });
  expect(screen.getByText('{"ü": 1}')).toBeTruthy();
  expect(screen.getByText("ValueError in a.py, line 3")).toBeTruthy();
  expect(screen.getByText("Happened twice")).toBeTruthy();
});

test("names a file and describes binary content", () => {
  show({ kind: "corpus", name: "a b.py", content_base64: btoa("\xff\xfe\x00") });
  expect(screen.getByText(/a b\.py/)).toBeTruthy();
  expect(screen.getByText(/3 bytes that are not text/)).toBeTruthy();
});
