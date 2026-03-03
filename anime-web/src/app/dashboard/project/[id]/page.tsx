"use client";
import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api } from "@/lib/api";
import type { Project, Chapter, Character, Episode } from "@/types";
import {
  BookOpen,
  Users,
  Film,
  Play,
  Clock,
  CheckCircle2,
  ImageIcon,
  X,
  RefreshCw,
  AlertCircle,
} from "lucide-react";

export default function ProjectPage() {
  const params = useParams();
  const router = useRouter();
  const projectId = Number(params.id);
  const [generating, setGenerating] = useState(false);
  const [project, setProject] = useState<Project | null>(null);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [episodes, setEpisodes] = useState<Episode[]>([]);
  const [images, setImages] = useState<string[]>([]);
  const [jobs, setJobs] = useState<import("@/types").GenerationJob[]>([]);
  const [loading, setLoading] = useState(true);
  const [lightboxImage, setLightboxImage] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);
  const [activeTab, setActiveTab] = useState<
    "overview" | "chapters" | "characters" | "episodes" | "images"
  >("overview");

  useEffect(() => {
    Promise.all([
      api.getProject(projectId),
      api.getChapters(projectId),
      api.getCharacters(projectId),
      api.getEpisodes(projectId),
      api.getProjectImages(projectId),
      api.getJobs(projectId),
    ])
      .then(([p, ch, char, ep, imgs, j]) => {
        setProject(p);
        setChapters(ch);
        setCharacters(char);
        setEpisodes(ep);
        setImages(imgs);
        setJobs(j);
        setLoading(false);
      })
      .catch(() => setLoading(false));
  }, [projectId]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="w-8 h-8 border-2 border-accent-blue border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (!project) {
    return <p className="text-text-secondary">Project not found.</p>;
  }

  const tabItems = [
    { id: "overview" as const, label: "Overview", icon: BookOpen },
    {
      id: "chapters" as const,
      label: `Chapters (${chapters.length})`,
      icon: BookOpen,
    },
    {
      id: "characters" as const,
      label: `Characters (${characters.length})`,
      icon: Users,
    },
    {
      id: "episodes" as const,
      label: `Episodes (${episodes.length})`,
      icon: Film,
    },
    {
      id: "images" as const,
      label: `Images (${images.length})`,
      icon: ImageIcon,
    },
  ];

  return (
    <div>
      {/* Header */}
      <div className="flex items-start gap-6 mb-8">
        <div className="w-24 h-32 bg-gradient-to-br from-accent-blue/20 to-accent-purple/20 rounded-xl flex items-center justify-center shrink-0">
          {project.cover_image_url ? (
            <img
              src={project.cover_image_url}
              alt={project.title}
              className="w-full h-full object-cover rounded-xl"
            />
          ) : (
            <span className="text-3xl font-black text-text-muted/30">
              {project.title[0]}
            </span>
          )}
        </div>
        <div className="flex-1">
          <h1 className="text-3xl font-bold mb-1">{project.title}</h1>
          {project.synopsis && (
            <p className="text-text-secondary mb-3">{project.synopsis}</p>
          )}
          <div className="flex items-center gap-4 text-sm text-text-muted">
            <span className="flex items-center gap-1.5">
              <BookOpen className="w-4 h-4" />
              {chapters.length} chapters
            </span>
            <span className="flex items-center gap-1.5">
              <Users className="w-4 h-4" />
              {characters.length} characters
            </span>
            <span className="flex items-center gap-1.5">
              <Film className="w-4 h-4" />
              {episodes.length} episodes
            </span>
          </div>
        </div>
        <button
          onClick={async () => {
            setGenerating(true);
            try {
              const job = await api.startGeneration(projectId);
              router.push(`/dashboard/generate/${projectId}/${job.id}`);
            } catch {
              setGenerating(false);
            }
          }}
          disabled={generating || chapters.length === 0}
          className="px-5 py-2.5 bg-accent-blue text-white font-medium rounded-xl
                     hover:bg-accent-blue/90 transition-all flex items-center gap-2
                     disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <Play className="w-4 h-4" />
          {generating ? "Starting..." : "Generate Episode"}
        </button>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 border-b border-border mb-6">
        {tabItems.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 transition-all -mb-px
              ${
                activeTab === tab.id
                  ? "border-accent-blue text-accent-blue"
                  : "border-transparent text-text-secondary hover:text-text-primary"
              }`}
          >
            <tab.icon className="w-4 h-4" />
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {activeTab === "overview" && (
        <div className="grid md:grid-cols-3 gap-6">
          <div className="bg-bg-card border border-border rounded-xl p-6">
            <h3 className="text-sm font-medium text-text-secondary mb-1">
              Status
            </h3>
            <p className="text-lg font-semibold flex items-center gap-2">
              {project.status === "completed" ? (
                <CheckCircle2 className="w-5 h-5 text-green-400" />
              ) : (
                <Clock className="w-5 h-5 text-text-muted" />
              )}
              {project.status.charAt(0).toUpperCase() +
                project.status.slice(1)}
            </p>
          </div>
          <div className="bg-bg-card border border-border rounded-xl p-6">
            <h3 className="text-sm font-medium text-text-secondary mb-1">
              Total Words
            </h3>
            <p className="text-lg font-semibold">
              {chapters
                .reduce((sum, ch) => sum + ch.word_count, 0)
                .toLocaleString()}
            </p>
          </div>
          <div className="bg-bg-card border border-border rounded-xl p-6">
            <h3 className="text-sm font-medium text-text-secondary mb-1">
              Created
            </h3>
            <p className="text-lg font-semibold">
              {new Date(project.created_at).toLocaleDateString()}
            </p>
          </div>
        </div>
      )}

      {activeTab === "chapters" && (
        <div className="space-y-2">
          {chapters.length === 0 ? (
            <p className="text-text-secondary py-8 text-center">
              No chapters added yet.
            </p>
          ) : (
            chapters.map((ch) => (
              <div
                key={ch.id}
                className="bg-bg-card border border-border rounded-xl px-5 py-3 flex items-center justify-between"
              >
                <div>
                  <span className="text-text-muted text-sm mr-3">
                    Ch. {ch.chapter_number}
                  </span>
                  <span className="font-medium">
                    {ch.title || `Chapter ${ch.chapter_number}`}
                  </span>
                </div>
                <span className="text-text-muted text-sm">
                  {ch.word_count.toLocaleString()} words
                </span>
              </div>
            ))
          )}
        </div>
      )}

      {activeTab === "characters" && (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {characters.length === 0 ? (
            <p className="text-text-secondary py-8 text-center col-span-full">
              Characters will be extracted when you generate an episode.
            </p>
          ) : (
            characters.map((char) => (
              <div
                key={char.id}
                className="bg-bg-card border border-border rounded-xl p-5"
              >
                <div className="flex items-center gap-3 mb-2">
                  <div className="w-10 h-10 bg-accent-purple/20 rounded-full flex items-center justify-center">
                    <span className="text-accent-purple font-bold">
                      {char.name[0]}
                    </span>
                  </div>
                  <div>
                    <h4 className="font-semibold">{char.name}</h4>
                    <span className="text-xs text-text-muted capitalize">
                      {char.role}
                    </span>
                  </div>
                </div>
                {char.visual_prompt && (
                  <p className="text-text-secondary text-sm line-clamp-3">
                    {char.visual_prompt}
                  </p>
                )}
              </div>
            ))
          )}
        </div>
      )}

      {activeTab === "episodes" && (
        <div className="space-y-3">
          {episodes.length === 0 && jobs.length === 0 ? (
            <p className="text-text-secondary py-8 text-center">
              No episodes generated yet. Click &quot;Generate Episode&quot; to
              start.
            </p>
          ) : (
            <>
              {episodes.map((ep) => (
                <div
                  key={ep.id}
                  className="bg-bg-card border border-border rounded-xl p-5 flex items-center justify-between"
                >
                  <div>
                    <h4 className="font-semibold">
                      Episode {ep.episode_number}
                      {ep.title ? ` — ${ep.title}` : ""}
                    </h4>
                    {ep.duration_seconds && (
                      <span className="text-text-muted text-sm">
                        {Math.floor(ep.duration_seconds / 60)}:
                        {String(Math.floor(ep.duration_seconds % 60)).padStart(
                          2,
                          "0"
                        )}
                      </span>
                    )}
                  </div>
                  <span
                    className={`text-sm font-medium ${
                      ep.status === "completed"
                        ? "text-green-400"
                        : "text-text-muted"
                    }`}
                  >
                    {ep.status}
                  </span>
                </div>
              ))}

              {/* Failed jobs with retry */}
              {jobs
                .filter((j) => j.status === "failed")
                .map((job) => (
                  <div
                    key={`job-${job.id}`}
                    className="bg-bg-card border border-accent-coral/30 rounded-xl p-5 flex items-center justify-between"
                  >
                    <div className="flex items-center gap-3">
                      <AlertCircle className="w-5 h-5 text-accent-coral shrink-0" />
                      <div>
                        <h4 className="font-semibold text-accent-coral">
                          Job #{job.id} — Failed
                        </h4>
                        <span className="text-text-muted text-sm">
                          {job.error_message
                            ? job.error_message.slice(0, 80) + (job.error_message.length > 80 ? "..." : "")
                            : `Failed at ${job.current_stage}`}
                        </span>
                      </div>
                    </div>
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
                      className="px-4 py-2 bg-accent-coral/10 border border-accent-coral/30 text-accent-coral font-medium rounded-lg
                                 hover:bg-accent-coral/20 transition-all flex items-center gap-2
                                 disabled:opacity-50 disabled:cursor-not-allowed shrink-0"
                    >
                      <RefreshCw className={`w-4 h-4 ${retrying ? "animate-spin" : ""}`} />
                      Retry
                    </button>
                  </div>
                ))}
            </>
          )}
        </div>
      )}

      {activeTab === "images" && (
        <div>
          {images.length === 0 ? (
            <p className="text-text-secondary py-8 text-center">
              No images generated yet. Images appear here during and after generation.
            </p>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
              {images.map((filename) => (
                <button
                  key={filename}
                  onClick={() => setLightboxImage(filename)}
                  className="group relative aspect-square bg-bg-card border border-border rounded-xl overflow-hidden hover:border-accent-blue/50 transition-all"
                >
                  <img
                    src={`http://127.0.0.1:8000/media/projects/${projectId}/images/${filename}`}
                    alt={filename}
                    className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-200"
                    loading="lazy"
                  />
                  <div className="absolute bottom-0 inset-x-0 bg-gradient-to-t from-black/70 to-transparent p-2">
                    <span className="text-xs text-white/80 font-mono">
                      {filename.replace(/\.\w+$/, "")}
                    </span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Lightbox modal */}
      {lightboxImage && (
        <div
          className="fixed inset-0 bg-black/80 z-50 flex items-center justify-center p-4"
          onClick={() => setLightboxImage(null)}
        >
          <button
            onClick={() => setLightboxImage(null)}
            className="absolute top-4 right-4 text-white/70 hover:text-white p-2"
          >
            <X className="w-6 h-6" />
          </button>
          <img
            src={`http://127.0.0.1:8000/media/projects/${projectId}/images/${lightboxImage}`}
            alt={lightboxImage}
            className="max-w-full max-h-[90vh] object-contain rounded-lg"
            onClick={(e) => e.stopPropagation()}
          />
        </div>
      )}
    </div>
  );
}
