import type { AxiosResponse } from "axios";

/** Files are fetched first and then handed to the browser, so that a failure can be shown on the page. */
export function saveFile(response: AxiosResponse<Blob>, fallback: string) {
  const header = String(response.headers["content-disposition"] ?? "");
  const url = URL.createObjectURL(response.data);
  const link = document.createElement("a");
  link.href = url;
  link.download = /filename="?([^";]+)"?/.exec(header)?.[1] ?? fallback;
  document.body.append(link);
  link.click();
  link.remove();
  // The browser needs the address until it has started the download.
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
