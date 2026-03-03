"use client";
import { useState, useRef } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useDebounce } from "@/hooks/useDebounce";
import {
  Search,
  Link as LinkIcon,
  FileText,
  Type,
  Loader2,
  BookOpen,
  ExternalLink,
} from "lucide-react";
import { useEffect } from "react";

const tabs = [
  { id: "search", label: "Search", icon: Search },
  { id: "url", label: "URL", icon: LinkIcon },
  { id: "pdf", label: "PDF", icon: FileText },
  { id: "text", label: "Paste Text", icon: Type },
] as const;

type TabId = (typeof tabs)[number]["id"];

interface SearchResult {
  title: string;
  url: string;
  source: string;
}

export default function NewProjectPage() {
  const [activeTab, setActiveTab] = useState<TabId>("search");
  const [title, setTitle] = useState("");
  const [url, setUrl] = useState("");
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const router = useRouter();

  // Search state
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [searching, setSearching] = useState(false);
  const debouncedQuery = useDebounce(searchQuery, 500);

  // URL resolve state
  const [resolving, setResolving] = useState(false);
  const [novelInfo, setNovelInfo] = useState<{
    title: string;
    author: string | null;
    cover_url: string | null;
    synopsis: string | null;
    chapters: { number: number; title: string }[];
  } | null>(null);

  // PDF state
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Search on debounced query change
  useEffect(() => {
    if (debouncedQuery.length < 2) {
      setSearchResults([]);
      return;
    }
    const doSearch = async () => {
      setSearching(true);
      setError("");
      try {
        const results = await api.searchNovels(debouncedQuery);
        setSearchResults(results);
      } catch {
        setSearchResults([]);
        setError("Search failed. Make sure lightnovel-crawler is installed (pip install lightnovel-crawler).");
      }
      setSearching(false);
    };
    doSearch();
  }, [debouncedQuery]);

  const handleSelectSearchResult = async (result: SearchResult) => {
    setLoading(true);
    setError("");
    try {
      const project = await api.createProject({
        title: result.title,
        novel_url: result.url,
      });
      router.push(`/dashboard/project/${project.id}`);
    } catch {
      setError("Failed to create project");
      setLoading(false);
    }
  };

  const handleResolveUrl = async () => {
    if (!url.trim()) {
      setError("URL is required");
      return;
    }
    setResolving(true);
    setError("");
    setNovelInfo(null);
    try {
      const info = await api.resolveNovelUrl(url);
      setNovelInfo(info);
      setTitle(info.title);
    } catch {
      setError("Could not resolve novel from this URL. Make sure lightnovel-crawler supports it.");
    }
    setResolving(false);
  };

  const handleCreateFromUrl = async () => {
    if (!title.trim()) {
      setError("Title is required");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const project = await api.createProject({
        title,
        novel_url: url,
        synopsis: novelInfo?.synopsis || undefined,
      });
      router.push(`/dashboard/project/${project.id}`);
    } catch {
      setError("Failed to create project");
      setLoading(false);
    }
  };

  const handlePdfUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    setError("");
    try {
      const chapters = await api.uploadPdf(file);
      const projectTitle = title.trim() || file.name.replace(/\.pdf$/i, "");
      const project = await api.createProject({ title: projectTitle });
      await api.createChapters(
        project.id,
        chapters.map((ch) => ({
          chapter_number: ch.number,
          title: ch.title,
          source_text: ch.text,
        }))
      );
      router.push(`/dashboard/project/${project.id}`);
    } catch {
      setError("Failed to process PDF");
      setLoading(false);
    }
  };

  const handleCreateFromText = async () => {
    if (!title.trim()) {
      setError("Title is required");
      return;
    }
    if (text.length < 500) {
      setError("Text must be at least 500 characters");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const project = await api.createProject({ title });
      await api.createChapters(project.id, [
        { chapter_number: 1, title: "Chapter 1", source_text: text },
      ]);
      router.push(`/dashboard/project/${project.id}`);
    } catch {
      setError("Failed to create project");
      setLoading(false);
    }
  };

  return (
    <div>
      <h1 className="text-3xl font-bold mb-2">New Project</h1>
      <p className="text-text-secondary mb-8">
        Add a web novel to convert into anime episodes
      </p>

      {/* Tabs */}
      <div className="flex gap-1 bg-bg-secondary rounded-xl p-1 mb-8 w-fit">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => {
              setActiveTab(tab.id);
              setError("");
            }}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all
              ${
                activeTab === tab.id
                  ? "bg-accent-blue text-white"
                  : "text-text-secondary hover:text-text-primary"
              }`}
          >
            <tab.icon className="w-4 h-4" />
            {tab.label}
          </button>
        ))}
      </div>

      {error && (
        <div className="bg-accent-coral/10 border border-accent-coral/30 text-accent-coral rounded-lg px-4 py-3 text-sm mb-6">
          {error}
        </div>
      )}

      {/* Search Tab */}
      {activeTab === "search" && (
        <div className="bg-bg-card border border-border rounded-2xl p-8">
          <h2 className="text-lg font-semibold mb-4">Search Web Novels</h2>
          <div className="relative mb-4">
            <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-text-muted" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search for a novel (e.g., Solo Leveling, Mushoku Tensei)..."
              className="w-full bg-bg-primary border border-border rounded-lg pl-12 pr-4 py-3
                         focus:outline-none focus:border-accent-blue transition-colors text-text-primary"
            />
            {searching && (
              <Loader2 className="absolute right-4 top-1/2 -translate-y-1/2 w-5 h-5 text-accent-blue animate-spin" />
            )}
          </div>

          {/* Search Results */}
          {searchResults.length > 0 && (
            <div className="space-y-2">
              {searchResults.map((result, i) => (
                <button
                  key={i}
                  onClick={() => handleSelectSearchResult(result)}
                  disabled={loading}
                  className="w-full text-left bg-bg-primary border border-border rounded-xl px-5 py-4
                             hover:border-accent-blue/30 hover:bg-bg-card-hover transition-all flex items-center gap-4 group"
                >
                  <BookOpen className="w-5 h-5 text-text-muted group-hover:text-accent-blue shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="font-medium truncate group-hover:text-accent-blue transition-colors">
                      {result.title}
                    </p>
                    <p className="text-sm text-text-muted truncate">
                      {result.source}
                    </p>
                  </div>
                  {result.url && (
                    <ExternalLink className="w-4 h-4 text-text-muted shrink-0" />
                  )}
                </button>
              ))}
            </div>
          )}

          {!searching && searchQuery.length >= 2 && searchResults.length === 0 && (
            <p className="text-text-muted text-sm text-center py-4">
              No results found for &quot;{searchQuery}&quot;
            </p>
          )}

          {searchQuery.length < 2 && (
            <p className="text-text-muted text-sm">
              Type at least 2 characters to search
            </p>
          )}
        </div>
      )}

      {/* URL Tab */}
      {activeTab === "url" && (
        <div className="bg-bg-card border border-border rounded-2xl p-8 space-y-4">
          <h2 className="text-lg font-semibold mb-4">Import from URL</h2>
          <div>
            <label className="block text-sm font-medium text-text-secondary mb-1.5">
              Novel URL
            </label>
            <div className="flex gap-2">
              <input
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                className="flex-1 bg-bg-primary border border-border rounded-lg px-4 py-3
                           focus:outline-none focus:border-accent-blue transition-colors text-text-primary"
                placeholder="https://novelupdates.com/series/..."
              />
              <button
                onClick={handleResolveUrl}
                disabled={resolving || !url.trim()}
                className="px-5 py-3 bg-bg-secondary border border-border text-text-primary font-medium rounded-lg
                           hover:border-accent-blue/30 transition-all disabled:opacity-50 shrink-0"
              >
                {resolving ? (
                  <Loader2 className="w-5 h-5 animate-spin" />
                ) : (
                  "Resolve"
                )}
              </button>
            </div>
          </div>

          {/* Resolved novel info */}
          {novelInfo && (
            <div className="bg-bg-primary border border-accent-blue/20 rounded-xl p-5 space-y-3">
              <div className="flex items-start gap-4">
                {novelInfo.cover_url && (
                  <img
                    src={novelInfo.cover_url}
                    alt={novelInfo.title}
                    className="w-16 h-24 object-cover rounded-lg"
                  />
                )}
                <div>
                  <h3 className="font-semibold text-lg">{novelInfo.title}</h3>
                  {novelInfo.author && (
                    <p className="text-text-secondary text-sm">
                      by {novelInfo.author}
                    </p>
                  )}
                  <p className="text-text-muted text-sm mt-1">
                    {novelInfo.chapters.length} chapters found
                  </p>
                </div>
              </div>
              {novelInfo.synopsis && (
                <p className="text-text-secondary text-sm line-clamp-3">
                  {novelInfo.synopsis}
                </p>
              )}
            </div>
          )}

          <div>
            <label className="block text-sm font-medium text-text-secondary mb-1.5">
              Project Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full bg-bg-primary border border-border rounded-lg px-4 py-3
                         focus:outline-none focus:border-accent-blue transition-colors text-text-primary"
              placeholder="Novel title"
            />
          </div>

          <button
            onClick={handleCreateFromUrl}
            disabled={loading || !title.trim()}
            className="px-6 py-3 bg-accent-blue text-white font-medium rounded-lg
                       hover:bg-accent-blue/90 transition-all disabled:opacity-50"
          >
            {loading ? "Creating..." : "Create Project"}
          </button>
        </div>
      )}

      {/* PDF Tab */}
      {activeTab === "pdf" && (
        <div className="bg-bg-card border border-border rounded-2xl p-8 space-y-4">
          <h2 className="text-lg font-semibold mb-4">Upload PDF</h2>
          <div>
            <label className="block text-sm font-medium text-text-secondary mb-1.5">
              Project Title (optional)
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full bg-bg-primary border border-border rounded-lg px-4 py-3
                         focus:outline-none focus:border-accent-blue transition-colors text-text-primary"
              placeholder="Leave blank to use filename"
            />
          </div>
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf"
            onChange={handlePdfUpload}
            className="hidden"
          />
          <button
            onClick={() => fileInputRef.current?.click()}
            disabled={loading}
            className="w-full border-2 border-dashed border-border rounded-xl p-12 text-center
                       hover:border-accent-blue/30 hover:bg-bg-card-hover transition-all cursor-pointer"
          >
            {loading ? (
              <Loader2 className="w-12 h-12 text-accent-blue mx-auto mb-4 animate-spin" />
            ) : (
              <FileText className="w-12 h-12 text-text-muted mx-auto mb-4" />
            )}
            <p className="text-text-secondary">
              {loading
                ? "Processing PDF..."
                : "Click to select a PDF file"}
            </p>
          </button>
        </div>
      )}

      {/* Text Tab */}
      {activeTab === "text" && (
        <div className="bg-bg-card border border-border rounded-2xl p-8 space-y-4">
          <h2 className="text-lg font-semibold mb-4">Paste Novel Text</h2>
          <div>
            <label className="block text-sm font-medium text-text-secondary mb-1.5">
              Project Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full bg-bg-primary border border-border rounded-lg px-4 py-3
                         focus:outline-none focus:border-accent-blue transition-colors text-text-primary"
              placeholder="Novel title"
              required
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-text-secondary mb-1.5">
              Chapter Text{" "}
              <span className="text-text-muted">
                ({text.length} chars, min 500)
              </span>
            </label>
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              rows={12}
              className="w-full bg-bg-primary border border-border rounded-lg px-4 py-3
                         focus:outline-none focus:border-accent-blue transition-colors text-text-primary
                         resize-y font-mono text-sm"
              placeholder="Paste the chapter text here..."
            />
          </div>
          <button
            onClick={handleCreateFromText}
            disabled={loading || text.length < 500}
            className="px-6 py-3 bg-accent-blue text-white font-medium rounded-lg
                       hover:bg-accent-blue/90 transition-all disabled:opacity-50"
          >
            {loading ? "Creating..." : "Create Project"}
          </button>
        </div>
      )}
    </div>
  );
}
