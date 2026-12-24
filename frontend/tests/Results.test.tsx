import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import type { Check } from "../src/api/client";
import { Results } from "../src/components/Results";
import { SectionList } from "../src/components/SectionList";

const check = (id: string, section: string) => ({ id, section, title: id, status: "pass" }) as unknown as Check;
const checks = [...Array.from({ length: 30 }, (_, i) => check(`edge ${i}`, "edge")), check("lint", "setup")];

test("shows the latest results first", () => {
  render(<Results checks={checks} onLatest={() => {}} />);
  const titles = screen.getAllByRole("listitem").map((item) => item.textContent);
  expect(titles).toHaveLength(20);
  expect(titles.slice(0, 2)).toEqual(["lint", "edge 29"]);
});

test("shows all results of a chosen section and leads back", async () => {
  const back = vi.fn();
  render(<Results checks={checks} section="edge" onLatest={back} />);
  expect(screen.getByRole("heading").textContent).toBe("Edge cases");
  expect(screen.getAllByRole("listitem")).toHaveLength(30);
  await userEvent.click(screen.getByRole("button", { name: "Show latest" }));
  expect(back).toHaveBeenCalled();
});

test("only sections that have started can be chosen", () => {
  render(
    <SectionList
      items={[
        { section: "setup", status: "pass" },
        { section: "edge", status: "waiting" },
      ]}
      onSelect={() => {}}
    />,
  );
  expect(screen.getAllByRole("button").map((button) => button.textContent)).toEqual(["Setup"]);
});
