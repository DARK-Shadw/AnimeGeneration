"use client";
import { useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { animate } from "animejs";
import { useSSE } from "@/hooks/useSSE";
import { api } from "@/lib/api";
import {
  BookOpen,
  Users,
  Palette,
  Mic,
  Sparkles,
  Image,
  Volume2,
  Film,
  Clapperboard,
  Star,
  CheckCircle2,
  Loader2,
  AlertCircle,
  RefreshCw,
} from "lucide-react";

const STAGES = [
  { key: "ingest", label: "Text Ingestion", icon: BookOpen },
  { key: "characters", label: "Character Analysis", icon: Users },
  { key: "portraits", label: "Portrait Generation", icon: Palette },
  { key: "voice_enroll", label: "Voice Casting", icon: Mic },
  { key: "scene_parse", label: "Storyboard Creation", icon: Sparkles },
  { key: "image_gen", label: "Image Generation", icon: Image },
  { key: "tts", label: "Voice Acting", icon: Volume2 },
  { key: "video_gen", label: "Video Generation", icon: Film },
  { key: "assembly", label: "Video Assembly", icon: Clapperboard },
  { key: "critic", label: "Quality Review", icon: Star },
];

export default function GenerateProgressPage() {
  const params = useParams();
  const router = useRouter();
  const projectId = Number(params.projectId);
  const jobId = Number(params.jobId);
  const { data, connected } = useSSE(projectId, jobId);
  const hasAnimatedComplete = useRef(false);
  const stageDetails = useRef<Record<string, string>>({});
  const [retrying, setRetrying] = useState(false);

  // Track last detail message per stage
  useEffect(() => {
    if (data?.stage && data?.detail) {
      stageDetails.current[data.stage] = data.detail;
    }
  }, [data?.stage, data?.detail]);

  useEffect(() => {
    if (data?.status === "completed" && !hasAnimatedComplete.current) {
      hasAnimatedComplete.current = true;
      animate(".complete-badge", {
        scale: [0, 1.2, 1],
        opacity: [0, 1],
        duration: 800,
        ease: "outBack",
      });
    }
  }, [data?.status]);

  const currentStageIndex = data?.stage
    ? STAGES.findIndex((s) => s.key === data.stage)
    : -1;

  const statusText = !data
    ? "Connecting to generation server..."
    : data.status === "completed"
    ? "Your episode is ready!"
    : data.status === "failed"
    ? "Generation failed"
    : data.status === "queued"
    ? "Queued — starting pipeline..."
    : `Generating — ${Math.round(data.progress)}% complete`;

  return (
    <div className="max-w-2xl mx-auto">
      <h1 className="text-3xl font-bold mb-2">Generating Episode</h1>
      <p className="text-text-secondary mb-2">{statusText}</p>

      {/* Connection status */}
      <div className="flex items-center gap-2 mb-6">
        <div
          className={`w-2 h-2 rounded-full ${
            connected
              ? "bg-green-400 animate-pulse"
              : data?.status === "completed"
              ? "bg-green-400"
              : data?.status === "failed"
              ? "bg-accent-coral"
              : "bg-yellow-400 animate-pulse"
          }`}
        />
        <span className="text-xs text-text-muted">
          {connected
            ? "Live"
            : data?.status === "completed"
            ? "Done"
            : data?.status === "failed"
            ? "Failed"
            : "Connecting..."}
        </span>
      </div>

      {/* Progress bar */}
      <div className="bg-bg-secondary rounded-full h-3 mb-8 overflow-hidden">
        <div
          className="h-full bg-gradient-to-r from-accent-blue to-accent-purple rounded-full transition-all duration-500"
          style={{ width: `${data?.progress ?? 0}%` }}
        />
      </div>

      {/* Stage list */}
      <div className="space-y-3 mb-8">
        {STAGES.map((stage, i) => {
          const isActive =
            stage.key === data?.stage &&
            data?.status !== "completed" &&
            data?.status !== "failed";
          const isComplete =
            (currentStageIndex >= 0 && i < currentStageIndex) ||
            data?.status === "completed";
          const Icon = stage.icon;

          return (
            <div
              key={stage.key}
              className={`flex items-center gap-4 px-5 py-3 rounded-xl border transition-all ${
                isActive
                  ? "bg-accent-blue/10 border-accent-blue/30"
                  : isComplete
                  ? "bg-bg-card border-green-500/20"
                  : "bg-bg-card border-border opacity-50"
              }`}
            >
              <div className="w-8 h-8 flex items-center justify-center">
                {isComplete ? (
                  <CheckCircle2 className="w-5 h-5 text-green-400" />
                ) : isActive ? (
                  <Loader2 className="w-5 h-5 text-accent-blue animate-spin" />
                ) : (
                  <Icon className="w-5 h-5 text-text-muted" />
                )}
              </div>
              <span
                className={`font-medium ${
                  isActive
                    ? "text-accent-blue"
                    : isComplete
                    ? "text-green-400"
                    : "text-text-muted"
                }`}
              >
                {stage.label}
              </span>
              {isActive && data?.detail && (
                <span className="ml-auto text-sm text-text-secondary truncate max-w-[250px]">
                  {data.detail}
                </span>
              )}
              {isComplete && stageDetails.current[stage.key] && (
                <span className="ml-auto text-xs text-text-muted truncate max-w-[300px]">
                  {stageDetails.current[stage.key]}
                </span>
              )}
            </div>
          );
        })}
      </div>

      {/* Status messages */}
      {data?.status === "completed" && (
        <div className="text-center">
          <div className="complete-badge opacity-0 inline-flex items-center gap-2 px-6 py-3 bg-green-500/10 border border-green-500/30 text-green-400 rounded-xl font-semibold mb-4">
            <CheckCircle2 className="w-5 h-5" />
            Episode Generated Successfully
          </div>
          <div className="mt-4">
            <button
              onClick={() => router.push(`/dashboard/project/${projectId}`)}
              className="px-6 py-3 bg-accent-blue text-white font-medium rounded-xl hover:bg-accent-blue/90 transition-all"
            >
              View Episode
            </button>
          </div>
        </div>
      )}

      {data?.status === "failed" && (
        <div className="text-center space-y-3">
          <div className="inline-flex items-center gap-2 px-6 py-3 bg-accent-coral/10 border border-accent-coral/30 text-accent-coral rounded-xl">
            <AlertCircle className="w-5 h-5" />
            {data.detail || "An error occurred during generation"}
          </div>
          {data.error && (
            <pre className="text-left text-xs text-text-muted bg-bg-secondary rounded-lg p-4 overflow-x-auto max-h-40">
              {data.error}
            </pre>
          )}
          <div className="flex items-center justify-center gap-3 mt-4">
            <button
              onClick={async () => {
                setRetrying(true);
                try {
                  const newJob = await api.retryGeneration(projectId);
                  router.push(`/dashboard/generate/${projectId}/${newJob.id}`);
                } catch {
                  setRetrying(false);
                }
              }}
              disabled={retrying}
              className="px-5 py-2.5 bg-accent-blue text-white font-medium rounded-xl
                         hover:bg-accent-blue/90 transition-all flex items-center gap-2
                         disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <RefreshCw className={`w-4 h-4 ${retrying ? "animate-spin" : ""}`} />
              {retrying ? "Retrying..." : "Retry"}
            </button>
            <button
              onClick={() => router.push(`/dashboard/project/${projectId}`)}
              className="px-5 py-2.5 bg-bg-card border border-border text-text-primary font-medium rounded-xl hover:bg-bg-secondary transition-all"
            >
              Back to Project
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
