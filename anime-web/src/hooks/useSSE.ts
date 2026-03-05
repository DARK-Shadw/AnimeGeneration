"use client";
import { useEffect, useRef, useState, useCallback } from "react";
import { api, API_BASE } from "@/lib/api";

interface SSEProgress {
  status: string;
  stage: string;
  progress: number;
  detail: string;
  error?: string | null;
}

export function useSSE(projectId: number | null, jobId: number | null) {
  const [data, setData] = useState<SSEProgress | null>(null);
  const [connected, setConnected] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const stoppedRef = useRef(false);

  useEffect(() => {
    if (!projectId || !jobId) return;

    stoppedRef.current = false;

    const poll = async () => {
      // Retry loop — reconnect on stream close or error
      while (!stoppedRef.current) {
        const token = api.getToken();
        if (!token) {
          await new Promise((r) => setTimeout(r, 1000));
          continue;
        }

        const controller = new AbortController();
        abortRef.current = controller;

        try {
          const res = await fetch(
            `${API_BASE}/api/projects/${projectId}/generate/jobs/${jobId}/stream`,
            {
              headers: { Authorization: `Bearer ${token}` },
              signal: controller.signal,
            }
          );

          if (!res.ok) {
            // Job not found or auth error — don't retry forever
            setConnected(false);
            await new Promise((r) => setTimeout(r, 3000));
            continue;
          }

          const reader = res.body?.getReader();
          if (!reader) break;

          setConnected(true);
          const decoder = new TextDecoder();
          let buffer = "";

          while (!stoppedRef.current) {
            const { done, value } = await reader.read();
            if (done) break;

            buffer += decoder.decode(value, { stream: true });

            // Parse all complete SSE messages from the buffer
            const parts = buffer.split("\n\n");
            buffer = parts.pop() || ""; // Keep incomplete last part

            for (const part of parts) {
              for (const line of part.split("\n")) {
                if (line.startsWith("data: ")) {
                  try {
                    const parsed: SSEProgress = JSON.parse(line.slice(6));
                    setData(parsed);

                    if (
                      ["completed", "failed", "cancelled"].includes(
                        parsed.status
                      )
                    ) {
                      setConnected(false);
                      stoppedRef.current = true;
                      return;
                    }
                  } catch {
                    // Ignore malformed JSON
                  }
                }
              }
            }
          }
        } catch (err: unknown) {
          if (err instanceof DOMException && err.name === "AbortError") {
            return; // Intentional abort on unmount
          }
          setConnected(false);
        }

        // Stream closed without terminal status — reconnect after delay
        if (!stoppedRef.current) {
          setConnected(false);
          await new Promise((r) => setTimeout(r, 2000));
        }
      }
    };

    poll();

    return () => {
      stoppedRef.current = true;
      abortRef.current?.abort();
    };
  }, [projectId, jobId]);

  return { data, connected };
}
