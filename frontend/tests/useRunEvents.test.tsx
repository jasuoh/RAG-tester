import { act, renderHook } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { useRunEvents } from "../src/api/useRunEvents";

class FakeSource {
  static all: FakeSource[] = [];
  readyState = 1;
  onerror: (() => void) | null = null;
  closed = false;
  private listeners: Record<string, (event: { data: string; lastEventId: string }) => void> = {};
  constructor(public url: string) {
    FakeSource.all.push(this);
  }
  addEventListener(kind: string, listener: never) {
    this.listeners[kind] = listener;
  }
  close() {
    this.closed = true;
  }
  send(id: number, kind: string, data: object) {
    act(() => this.listeners[kind]?.({ data: JSON.stringify(data), lastEventId: String(id) }));
  }
}

const last = () => FakeSource.all.at(-1)!;
const check = (id: string, status = "pass") => ({ id, section: id.split(".")[0], title: id, status });

beforeEach(() => {
  FakeSource.all = [];
  vi.stubGlobal("EventSource", Object.assign(FakeSource, { CLOSED: 2 }));
});

test("collects sections, checks, the command and its output", () => {
  const { result } = renderHook(() => useRunEvents(3));
  expect(last().url).toBe("/api/runs/3/events?after=0");
  last().send(1, "state", { state: "running", verdict: null, reason: null });
  last().send(2, "section", { section: "setup", state: "running", at: 100 });
  last().send(3, "output", { command: ["uv", "sync"] });
  last().send(4, "output", { text: "one\n" });
  last().send(5, "output", { text: "two\n" });
  last().send(6, "timing", { active: true });
  last().send(7, "check", check("setup.files"));
  expect(result.current).toMatchObject({
    state: "running",
    timing: true,
    command: ["uv", "sync"],
    output: "one\ntwo\n",
    sections: { setup: { state: "running", startedAt: 100 } },
  });
  expect(result.current.checks.map((c) => c.id)).toEqual(["setup.files"]);
});

test("shows planted facts as they are found", () => {
  const { result } = renderHook(() => useRunEvents(3));
  last().send(1, "progress", { facts: ["open", "open"] });
  last().send(2, "progress", { facts: ["found", "missed"] });
  expect(result.current.facts).toEqual(["found", "missed"]);
});

test("a new command starts with empty output", () => {
  const { result } = renderHook(() => useRunEvents(3));
  last().send(1, "output", { text: "old" });
  last().send(2, "output", { command: ["make", "lint"] });
  expect(result.current.output).toBe("");
});

test("a section that starts again forgets its earlier results", () => {
  const { result } = renderHook(() => useRunEvents(3));
  last().send(1, "section", { section: "setup", state: "running", at: 1 });
  last().send(2, "check", check("setup.files", "fail"));
  last().send(3, "section", { section: "setup", state: "running", at: 9 });
  expect(result.current.checks).toEqual([]);
});

test("continues after the last event when the server was away", () => {
  vi.useFakeTimers();
  renderHook(() => useRunEvents(3));
  last().send(41, "check", check("setup.files"));
  last().readyState = 2;
  act(() => last().onerror?.());
  act(() => void vi.advanceTimersByTime(2000));
  expect(FakeSource.all).toHaveLength(2);
  expect(last().url).toBe("/api/runs/3/events?after=41");
  vi.useRealTimers();
});

test("stops listening at the end and when the page is left", () => {
  const { unmount } = renderHook(() => useRunEvents(3));
  last().send(1, "end", {});
  expect(last().closed).toBe(true);
  unmount();
  expect(FakeSource.all).toHaveLength(1);
});
