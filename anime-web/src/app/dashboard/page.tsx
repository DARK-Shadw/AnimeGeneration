"use client";
import { useEffect, useState, useRef } from "react";
import Link from "next/link";
import { animate, stagger } from "animejs";
import { api } from "@/lib/api";
import type { Project } from "@/types";
import { PlusCircle, Clock, CheckCircle2, AlertCircle } from "lucide-react";

const statusConfig: Record<
  string,
  { icon: typeof Clock; color: string; label: string }
> = {
  created: { icon: Clock, color: "text-text-muted", label: "Draft" },
  processing: { icon: Clock, color: "text-accent-blue", label: "Generating" },
  completed: {
    icon: CheckCircle2,
    color: "text-green-400",
    label: "Completed",
  },
  error: { icon: AlertCircle, color: "text-accent-coral", label: "Error" },
};

export default function DashboardPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const hasAnimated = useRef(false);

  useEffect(() => {
    api
      .getProjects()
      .then((data) => {
        setProjects(data.projects);
        setLoading(false);
      })
      .catch(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!loading && !hasAnimated.current && projects.length > 0) {
      hasAnimated.current = true;
      animate(".project-card", {
        opacity: [0, 1],
        translateY: [30, 0],
        scale: [0.95, 1],
        delay: stagger(80),
        duration: 600,
        ease: "outExpo",
      });
    }
  }, [loading, projects]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="w-8 h-8 border-2 border-accent-blue border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-3xl font-bold">My Library</h1>
          <p className="text-text-secondary mt-1">
            {projects.length} project{projects.length !== 1 ? "s" : ""}
          </p>
        </div>
        <Link
          href="/dashboard/new"
          className="flex items-center gap-2 px-5 py-2.5 bg-accent-blue text-white font-medium rounded-xl
                     hover:bg-accent-blue/90 transition-all"
        >
          <PlusCircle className="w-4 h-4" />
          New Project
        </Link>
      </div>

      {projects.length === 0 ? (
        <div className="text-center py-24">
          <div className="w-20 h-20 bg-bg-card rounded-2xl flex items-center justify-center mx-auto mb-6">
            <FilmIcon className="w-10 h-10 text-text-muted" />
          </div>
          <h2 className="text-xl font-semibold mb-2">No projects yet</h2>
          <p className="text-text-secondary mb-6">
            Create your first project to start converting novels into anime
          </p>
          <Link
            href="/dashboard/new"
            className="inline-flex items-center gap-2 px-6 py-3 bg-accent-blue text-white font-medium rounded-xl
                       hover:bg-accent-blue/90 transition-all"
          >
            <PlusCircle className="w-4 h-4" />
            Create First Project
          </Link>
        </div>
      ) : (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          {projects.map((project) => {
            const status = statusConfig[project.status] || statusConfig.created;
            const StatusIcon = status.icon;
            return (
              <Link
                key={project.id}
                href={`/dashboard/project/${project.id}`}
                className="project-card opacity-0 bg-bg-card border border-border rounded-2xl overflow-hidden
                           hover:border-accent-blue/30 hover:bg-bg-card-hover transition-all duration-300
                           hover:-translate-y-1 group"
              >
                <div className="h-40 bg-gradient-to-br from-accent-blue/10 to-accent-purple/10 flex items-center justify-center">
                  {project.cover_image_url ? (
                    <img
                      src={project.cover_image_url}
                      alt={project.title}
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <span className="text-4xl font-black text-text-muted/30">
                      {project.title[0]}
                    </span>
                  )}
                </div>
                <div className="p-5">
                  <h3 className="font-semibold text-lg mb-1 group-hover:text-accent-blue transition-colors truncate">
                    {project.title}
                  </h3>
                  {project.synopsis && (
                    <p className="text-text-secondary text-sm line-clamp-2 mb-3">
                      {project.synopsis}
                    </p>
                  )}
                  <div className="flex items-center justify-between">
                    <span
                      className={`flex items-center gap-1.5 text-xs font-medium ${status.color}`}
                    >
                      <StatusIcon className="w-3.5 h-3.5" />
                      {status.label}
                    </span>
                    <span className="text-xs text-text-muted">
                      {new Date(project.updated_at).toLocaleDateString()}
                    </span>
                  </div>
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}

function FilmIcon(props: React.SVGProps<SVGSVGElement>) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" {...props}>
      <rect width="18" height="18" x="3" y="3" rx="2" /><path d="M7 3v18M17 3v18M3 7.5h4M17 7.5h4M3 12h18M3 16.5h4M17 16.5h4" />
    </svg>
  );
}
