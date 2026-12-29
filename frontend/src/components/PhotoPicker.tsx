import { ImagePlus, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { Capabilities, Category } from "@/types/api";
import { Notice } from "./ui/Notice";

export interface PendingPhoto {
  id: string;
  file: File;
  view: string;
  url: string;
  /** Set once the server has it, so a second attempt does not send it twice. */
  uploadedId?: string;
}

const ACCEPTED = ["image/jpeg", "image/png", "image/webp"];
let counter = 0;

/** Returns what is wrong with a file, or null. The server checks the content again. */
export function photoProblem(file: Pick<File, "name" | "type" | "size">, maxMb: number): string | null {
  if (!ACCEPTED.includes(file.type)) return `${file.name} is not a JPG, PNG or WEBP photo.`;
  if (file.size > maxMb * 1024 * 1024) return `${file.name} is larger than ${maxMb} MB.`;
  return null;
}

interface PhotoPickerProps {
  views: Category["image_views"];
  limits: Capabilities["photos"];
  photos: PendingPhoto[];
  onChange: (photos: PendingPhoto[]) => void;
  disabled?: boolean;
}

/** One row per view, so the guidance and the photo belong together. */
export function PhotoPicker({ views, limits, photos, onChange, disabled }: PhotoPickerProps) {
  const [refused, setRefused] = useState<{ view: string; problems: string[] } | null>(null);
  const all = useRef(photos);
  all.current = photos;
  useEffect(
    () => () => {
      for (const photo of all.current) URL.revokeObjectURL(photo.url);
    },
    [],
  );

  function add(view: string, files: FileList | null) {
    const problems: string[] = [];
    const accepted: PendingPhoto[] = [];
    for (const file of files ?? []) {
      const problem = photoProblem(file, limits.max_mb);
      if (problem) problems.push(problem);
      else if (photos.length + accepted.length >= limits.max_per_upload) {
        problems.push(`${file.name} was left out. You can add ${limits.max_per_upload} photos at a time.`);
      } else {
        counter += 1;
        accepted.push({ id: `photo-${counter}`, file, view, url: URL.createObjectURL(file) });
      }
    }
    setRefused(problems.length ? { view, problems } : null);
    if (accepted.length) onChange([...photos, ...accepted]);
  }

  function remove(photo: PendingPhoto) {
    URL.revokeObjectURL(photo.url);
    onChange(photos.filter((item) => item.id !== photo.id));
  }

  return (
    <div className="space-y-4">
      <ul className="rows">
        {views.map((view) => {
          const own = photos.filter((photo) => photo.view === view.key);
          return (
            <li key={view.key} className="flex flex-wrap items-center gap-x-6 gap-y-3 py-3">
              <div className="min-w-40 flex-1">
                <p className="font-semibold">{view.label}</p>
                <p className="text-sm text-muted">{view.guidance}</p>
              </div>
              {own.map((photo) => (
                <div key={photo.id} className="relative">
                  <img
                    src={photo.url}
                    alt={`${view.label}: ${photo.file.name}`}
                    className="h-20 w-28 rounded-control border border-line bg-wash object-cover"
                  />
                  <button
                    type="button"
                    disabled={disabled}
                    onClick={() => remove(photo)}
                    aria-label={`Remove ${photo.file.name}`}
                    className="absolute -top-2 -right-2 grid size-8 place-items-center rounded-full border border-edge bg-surface text-ink hover:bg-danger-wash hover:text-danger"
                  >
                    <Trash2 aria-hidden className="size-4" />
                  </button>
                </div>
              ))}
              <label
                className={`inline-flex min-h-11 items-center gap-2 rounded-control border border-edge bg-surface px-3 py-2 font-semibold has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent ${
                  disabled ? "opacity-60" : "cursor-pointer hover:bg-wash"
                }`}
              >
                <ImagePlus aria-hidden className="size-4" />
                {own.length ? "Add another" : "Add photo"}
                <span className="sr-only">of: {view.label}</span>
                <input
                  type="file"
                  multiple
                  accept={ACCEPTED.join(",")}
                  disabled={disabled}
                  className="sr-only"
                  onChange={(event) => {
                    add(view.key, event.target.files);
                    event.target.value = ""; // so the same file can be chosen again after removing it
                  }}
                />
              </label>
              {refused?.view === view.key && (
                <Notice tone="error" className="w-full">
                  {refused.problems.map((problem) => (
                    <p key={problem}>{problem}</p>
                  ))}
                </Notice>
              )}
            </li>
          );
        })}
      </ul>
      <p className="text-sm text-muted">
        JPG, PNG or WEBP, up to {limits.max_mb} MB each. Location data is removed when a photo is stored.
      </p>
    </div>
  );
}
