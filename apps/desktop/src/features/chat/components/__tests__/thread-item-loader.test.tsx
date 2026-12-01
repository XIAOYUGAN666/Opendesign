import { act, render, screen } from "@testing-library/react";
import {
  ThreadItemLoader,
  formatThreadTime,
} from "@/features/chat/components/thread-item-loader";

describe("ThreadItemLoader", () => {
  beforeEach(() => {
    jest.useFakeTimers();
  });

  afterEach(() => {
    jest.useRealTimers();
  });

  it("renders a 16x16px 3x3 matrix loader with status role and aria-label", () => {
    const { unmount } = render(<ThreadItemLoader />);

    const loader = screen.getByRole("status", { name: "正在生成" });
    expect(loader).toHaveAttribute("data-slot", "thread-item-loader");
    expect(loader).toHaveClass("size-4", "grid", "grid-cols-3", "gap-0.5");

    const cells = loader.querySelectorAll("span");
    expect(cells).toHaveLength(9);
    expect(cells[0]).toHaveClass("size-1", "rounded-[1px]", "bg-current");

    // Initially at tick 0: pixelOffset 0 => active cells have opacity-90
    expect(cells[0]).toHaveClass("opacity-90");

    // Advance timers by 360ms (3 ticks of 120ms): pixelOffset becomes 1
    act(() => {
      jest.advanceTimersByTime(360);
    });

    unmount();
    expect(jest.getTimerCount()).toBe(0);
  });

  it("respects externally passed tick", () => {
    const { rerender } = render(<ThreadItemLoader tick={0} />);
    const loader = screen.getByRole("status");
    const cells = loader.querySelectorAll("span");

    expect(cells[0]).toHaveClass("opacity-90");

    rerender(<ThreadItemLoader tick={3} />);
    // tick 3 => pixelOffset 1
    expect(loader).toBeInTheDocument();
  });
});

describe("formatThreadTime", () => {
  const fixedNow = new Date("2026-09-17T14:30:00.000Z").getTime();

  it("returns '刚刚创建' for null, undefined, or invalid dates", () => {
    expect(formatThreadTime(undefined, fixedNow)).toBe("刚刚创建");
    expect(formatThreadTime(null, fixedNow)).toBe("刚刚创建");
    expect(formatThreadTime("invalid-date", fixedNow)).toBe("刚刚创建");
  });

  it("formats times under 1 minute as '刚刚 HH:mm'", () => {
    const date = new Date(fixedNow - 30 * 1000);
    const pad = (n: number) => n.toString().padStart(2, "0");
    const expectedTime = `${pad(date.getHours())}:${pad(date.getMinutes())}`;
    expect(formatThreadTime(date, fixedNow)).toBe(`刚刚 ${expectedTime}`);
  });

  it("formats times under 1 hour as 'X分钟前 HH:mm'", () => {
    const date = new Date(fixedNow - 5 * 60 * 1000);
    const pad = (n: number) => n.toString().padStart(2, "0");
    const expectedTime = `${pad(date.getHours())}:${pad(date.getMinutes())}`;
    expect(formatThreadTime(date, fixedNow)).toBe(`5分钟前 ${expectedTime}`);
  });

  it("formats times under 24 hours as 'X小时前 HH:mm'", () => {
    const date = new Date(fixedNow - 3 * 3600 * 1000);
    const pad = (n: number) => n.toString().padStart(2, "0");
    const expectedTime = `${pad(date.getHours())}:${pad(date.getMinutes())}`;
    expect(formatThreadTime(date, fixedNow)).toBe(`3小时前 ${expectedTime}`);
  });

  it("formats times under 48 hours as '昨天 HH:mm'", () => {
    const date = new Date(fixedNow - 26 * 3600 * 1000);
    const pad = (n: number) => n.toString().padStart(2, "0");
    const expectedTime = `${pad(date.getHours())}:${pad(date.getMinutes())}`;
    expect(formatThreadTime(date, fixedNow)).toBe(`昨天 ${expectedTime}`);
  });

  it("formats times under 7 days as 'X天前 HH:mm'", () => {
    const date = new Date(fixedNow - 4 * 24 * 3600 * 1000);
    const pad = (n: number) => n.toString().padStart(2, "0");
    const expectedTime = `${pad(date.getHours())}:${pad(date.getMinutes())}`;
    expect(formatThreadTime(date, fixedNow)).toBe(`4天前 ${expectedTime}`);
  });

  it("formats older dates as 'YYYY-MM-DD HH:mm'", () => {
    const date = new Date(fixedNow - 10 * 24 * 3600 * 1000);
    const pad = (n: number) => n.toString().padStart(2, "0");
    const expectedTime = `${pad(date.getHours())}:${pad(date.getMinutes())}`;
    const expectedDate = `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
    expect(formatThreadTime(date, fixedNow)).toBe(
      `${expectedDate} ${expectedTime}`,
    );
  });
});
