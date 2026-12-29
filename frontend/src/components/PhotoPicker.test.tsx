import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { views } from "@/testing/fixtures";
import { type PendingPhoto, photoProblem, PhotoPicker } from "./PhotoPicker";

const MB = 1024 * 1024;
const photo = (name: string, type = "image/jpeg") => new File(["x"], name, { type });

describe("photoProblem", () => {
  it.each(["image/jpeg", "image/png", "image/webp"])("accepts %s up to the limit", (type) => {
    expect(photoProblem({ name: "a", type, size: 10 * MB }, 10)).toBeNull();
  });
  it("names the file and the reason", () => {
    expect(photoProblem({ name: "a.gif", type: "image/gif", size: 1 }, 10)).toBe("a.gif is not a JPG, PNG or WEBP photo.");
    expect(photoProblem({ name: "a.jpg", type: "image/jpeg", size: 10 * MB + 1 }, 10)).toBe("a.jpg is larger than 10 MB.");
  });
});

describe("PhotoPicker", () => {
  const revoked = vi.fn();
  beforeEach(() => {
    revoked.mockReset();
    // jsdom has no object URLs.
    Object.assign(URL, { createObjectURL: (file: File) => `blob:${file.name}`, revokeObjectURL: revoked });
  });

  function Picker() {
    const [photos, setPhotos] = useState<PendingPhoto[]>([]);
    return (
      <PhotoPicker views={views} limits={{ max_mb: 10, max_per_upload: 2 }} photos={photos} onChange={setPhotos} />
    );
  }

  const row = (name: string) => within(screen.getByText(name).closest("li") as HTMLElement);
  // The file dialog can be told to show all files, so the types in `accept` are only a suggestion.
  const add = (view: string, ...files: File[]) =>
    userEvent.setup({ applyAccept: false }).upload(row(view).getByLabelText(/Add/), files);

  it("shows a preview in the row of its view, and removes it again", async () => {
    render(<Picker />);
    await add("Screen", photo("screen.jpg"));
    expect(row("Screen").getByRole("img").getAttribute("alt")).toBe("Screen: screen.jpg");
    expect(row("Front").queryByRole("img")).toBeNull();
    await userEvent.click(row("Screen").getByRole("button", { name: "Remove screen.jpg" }));
    expect(screen.queryByRole("img")).toBeNull();
    expect(revoked).toHaveBeenCalledWith("blob:screen.jpg");
  });

  it("explains a refused file in its own row, and keeps the good one beside it", async () => {
    render(<Picker />);
    await add("Screen", photo("notes.pdf", "application/pdf"), photo("crack.jpg"));
    expect(row("Screen").getByText("notes.pdf is not a JPG, PNG or WEBP photo.")).toBeTruthy();
    expect(row("Screen").getByRole("img")).toBeTruthy();
    expect(row("Front").queryByText(/notes.pdf/)).toBeNull();
  });

  it("stops at the number of photos that one upload may hold", async () => {
    render(<Picker />);
    await add("Front", photo("1.jpg"), photo("2.jpg"), photo("3.jpg"));
    expect(screen.getAllByRole("img")).toHaveLength(2);
    expect(row("Front").getByText("3.jpg was left out. You can add 2 photos at a time.")).toBeTruthy();
  });
});
