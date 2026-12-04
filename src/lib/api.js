export async function request(base, path, options = {}) {
  const { timeout = 12000, signal: parentSignal, ...fetchOptions } = options;
  const controller = new AbortController();
  let timedOut = false;
  const cancel = () => controller.abort();
  if (parentSignal?.aborted) cancel();
  parentSignal?.addEventListener("abort", cancel, { once: true });
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeout);
  try {
    const response = await fetch(`${base}${path}`, {
      ...fetchOptions,
      signal: controller.signal,
    });
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new Error(
        typeof body?.detail === "string"
          ? body.detail
          : `Request failed (${response.status}).`,
      );
    }
    // Await inside the try: the timeout includes downloading/decoding the body.
    return await (response.headers
      .get("content-type")
      ?.includes("application/json")
      ? response.json()
      : response.blob());
  } catch (error) {
    if (parentSignal?.aborted)
      throw new DOMException("Request cancelled", "AbortError");
    if (timedOut)
      throw new Error(
        "The server took too long to respond. Check the connection and try again.",
      );
    throw error;
  } finally {
    clearTimeout(timer);
    parentSignal?.removeEventListener("abort", cancel);
  }
}

export function filterQuery(filters) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value !== null && value !== undefined && value !== "")
      query.set(key, String(value));
  }
  return query;
}
