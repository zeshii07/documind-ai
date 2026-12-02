"use client";

import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type ChangeEvent,
} from "react";

import {
  Activity,
  ArrowRight,
  BookOpen,
  BrainCircuit,
  CircleHelp,
  File,
  FileText,
  FileUp,
  FolderOpen,
  LayoutDashboard,
  Menu,
  MessageSquare,
  MoreHorizontal,
  PanelRight,
  Plus,
  Search,
  Send,
  Settings2,
  ShieldCheck,
  Sparkles,
  X,
  Zap,
  LoaderCircle,
  RefreshCw,
} from "lucide-react";

// --------------------------------------------------
// TYPES
// --------------------------------------------------

type DocumentItem = {
  id: number;
  name: string;
  type: string;
  size: string;
  updated: string;
  color: string;
  status: string;
};

type ApiDocument = {
  id: number;
  user_id: number;
  filename: string;
  file_type: string;
  file_size: number;
  status: string;
  created_at: string;
};

type ChatSource = {
  document_id: number;
  page_number: number | null;
  chunk_index: number;
  similarity: number;
};

type ChatApiResponse = {
  question: string;
  answer: string;
  sources: ChatSource[];
  retrieved_chunks: number;
  model: string;
};

type ChatMessage = {
  id: number;
  role: "user" | "assistant";
  content: string;
  sources?: ChatSource[];
  retrievedChunks?: number;
  model?: string;
  isError?: boolean;
};

// --------------------------------------------------
// API CONFIGURATION
// --------------------------------------------------

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000";

// --------------------------------------------------
// HELPER FUNCTIONS
// --------------------------------------------------

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;

  const units = ["KB", "MB", "GB"];
  let size = bytes / 1024;
  let unitIndex = 0;

  while (size >= 1024 && unitIndex < units.length - 1) {
    size /= 1024;
    unitIndex++;
  }

  return `${size.toFixed(1)} ${units[unitIndex]}`;
}

function formatDate(dateString: string): string {
  const date = new Date(dateString);

  if (Number.isNaN(date.getTime())) {
    return "Unknown date";
  }

  return date.toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function getFileColor(type: string): string {
  switch (type.toLowerCase()) {
    case "pdf":
      return "text-rose-400";
    case "docx":
      return "text-blue-400";
    case "txt":
      return "text-emerald-400";
    default:
      return "text-slate-400";
  }
}

function mapApiDocument(doc: ApiDocument): DocumentItem {
  return {
    id: doc.id,
    name: doc.filename,
    type: doc.file_type.toLowerCase(),
    size: formatFileSize(doc.file_size),
    updated: formatDate(doc.created_at),
    color: getFileColor(doc.file_type),
    status: doc.status,
  };
}

async function getErrorMessage(response: Response): Promise<string> {
  try {
    const data = await response.json();

    if (typeof data.detail === "string") {
      return data.detail;
    }

    if (typeof data.message === "string") {
      return data.message;
    }

    return `Request failed with status ${response.status}.`;
  } catch {
    return `Request failed with status ${response.status}.`;
  }
}

// --------------------------------------------------
// REUSABLE COMPONENTS
// --------------------------------------------------

function FileIcon({
  type,
  className = "",
}: {
  type: string;
  className?: string;
}) {
  if (type.toLowerCase() === "pdf") {
    return <FileText className={className} />;
  }

  return <File className={className} />;
}

// --------------------------------------------------
// SUGGESTIONS
// --------------------------------------------------

const suggestions = [
  {
    icon: BookOpen,
    title: "Summarize my documents",
    description: "Get the key points from your uploaded files.",
    prompt: "Summarize the key points from my documents.",
  },
  {
    icon: Search,
    title: "Find specific information",
    description: "Search across your knowledge base.",
    prompt: "Find the most important information in my documents.",
  },
  {
    icon: BrainCircuit,
    title: "Explain a concept",
    description: "Understand complex topics in simple terms.",
    prompt: "Explain an important concept from my documents in simple terms.",
  },
  {
    icon: FileText,
    title: "Compare documents",
    description: "Identify similarities and differences.",
    prompt: "Compare the information across my uploaded documents.",
  },
];

// --------------------------------------------------
// MAIN DASHBOARD
// --------------------------------------------------

export default function Home() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [documentsLoading, setDocumentsLoading] = useState(true);
  const [documentsError, setDocumentsError] = useState("");

  const [userId, setUserId] = useState<number | null>(null);

  const [selectedDocument, setSelectedDocument] = useState<DocumentItem | null>(
    null,
  );

  const [activeNav, setActiveNav] = useState("Workspace");
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [contextOpen, setContextOpen] = useState(true);

  const [notice, setNotice] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadStage, setUploadStage] = useState("");

  // Real chat loading state
  const [chatLoading, setChatLoading] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);

  const hasMessages = messages.length > 0;

  // ------------------------------------------------
  // AUTO-SCROLL CHAT
  // ------------------------------------------------

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "end",
    });
  }, [messages, chatLoading]);

  // ------------------------------------------------
  // LOAD DOCUMENTS
  // ------------------------------------------------

  async function loadDocuments(id: number) {
    setDocumentsLoading(true);
    setDocumentsError("");

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/documents/?user_id=${id}`,
      );

      if (!response.ok) {
        throw new Error(await getErrorMessage(response));
      }

      const apiDocuments: ApiDocument[] = await response.json();
      const mappedDocuments = apiDocuments.map(mapApiDocument);

      setDocuments(mappedDocuments);

      setSelectedDocument((current) => {
        if (!current) return null;

        return mappedDocuments.find((doc) => doc.id === current.id) ?? null;
      });
    } catch (error) {
      console.error("Document loading error:", error);

      setDocumentsError(
        error instanceof Error ? error.message : "Unable to load documents.",
      );
    } finally {
      setDocumentsLoading(false);
    }
  }

  // ------------------------------------------------
  // GET DEVELOPMENT SESSION
  // ------------------------------------------------

  useEffect(() => {
    const controller = new AbortController();

    async function initializeDashboard() {
      try {
        const response = await fetch(`${API_BASE_URL}/api/session/dev`, {
          signal: controller.signal,
        });

        if (!response.ok) {
          throw new Error(await getErrorMessage(response));
        }

        const sessionData: { user_id: number } = await response.json();

        if (controller.signal.aborted) return;

        setUserId(sessionData.user_id);

        const documentsResponse = await fetch(
          `${API_BASE_URL}/api/documents/?user_id=${sessionData.user_id}`,
          {
            signal: controller.signal,
          },
        );

        if (!documentsResponse.ok) {
          throw new Error(await getErrorMessage(documentsResponse));
        }

        const apiDocuments: ApiDocument[] = await documentsResponse.json();

        if (controller.signal.aborted) return;

        setDocuments(apiDocuments.map(mapApiDocument));
      } catch (error) {
        if (error instanceof Error && error.name === "AbortError") {
          return;
        }

        console.error("Dashboard initialization error:", error);

        setDocumentsError(
          error instanceof Error
            ? error.message
            : "Unable to connect to the backend.",
        );
      } finally {
        if (!controller.signal.aborted) {
          setDocumentsLoading(false);
        }
      }
    }

    initializeDashboard();

    return () => controller.abort();
  }, []);

  // ------------------------------------------------
  // REAL DOCUMENT UPLOAD AND PROCESSING
  // ------------------------------------------------

  async function handleFileSelection(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];

    event.target.value = "";

    if (!file) return;

    if (!userId) {
      setNotice("Your development session is not ready. Please refresh.");
      return;
    }

    const allowedExtensions = [".pdf", ".docx", ".txt"];

    const extension = file.name
      .substring(file.name.lastIndexOf("."))
      .toLowerCase();

    if (!allowedExtensions.includes(extension)) {
      setNotice("Unsupported file type. Choose PDF, DOCX or TXT.");
      return;
    }

    const maxFileSize = 10 * 1024 * 1024;

    if (file.size > maxFileSize) {
      setNotice("File is too large. The maximum allowed size is 10 MB.");
      return;
    }

    setUploading(true);
    setNotice("");
    setUploadStage("Uploading document...");

    let uploadedDocumentId: number | null = null;

    try {
      const formData = new FormData();

      formData.append("user_id", String(userId));
      formData.append("file", file);

      const uploadResponse = await fetch(
        `${API_BASE_URL}/api/documents/upload`,
        {
          method: "POST",
          body: formData,
        },
      );

      if (!uploadResponse.ok) {
        throw new Error(await getErrorMessage(uploadResponse));
      }

      const uploadData = await uploadResponse.json();
      const uploadedDocument = uploadData.document ?? uploadData;

      const documentId = Number(uploadedDocument.id);

      if (!Number.isFinite(documentId) || documentId <= 0) {
        throw new Error(
          "Upload succeeded, but the response did not contain a valid document ID.",
        );
      }

      uploadedDocumentId = documentId;

      setUploadStage("Upload complete. Processing document...");

      const processResponse = await fetch(
        `${API_BASE_URL}/api/documents/${documentId}/process?user_id=${userId}`,
        {
          method: "POST",
        },
      );

      if (!processResponse.ok) {
        throw new Error(await getErrorMessage(processResponse));
      }

      setUploadStage("Processing complete. Refreshing library...");

      const refreshedResponse = await fetch(
        `${API_BASE_URL}/api/documents/?user_id=${userId}`,
      );

      if (!refreshedResponse.ok) {
        throw new Error(await getErrorMessage(refreshedResponse));
      }

      const refreshedDocuments: ApiDocument[] = await refreshedResponse.json();

      const mapped = refreshedDocuments.map(mapApiDocument);

      setDocuments(mapped);

      const newDocument = mapped.find((doc) => doc.id === documentId);

      if (newDocument) {
        setSelectedDocument(newDocument);
      }

      setNotice(`"${file.name}" was uploaded and processed successfully.`);
    } catch (error) {
      console.error("Upload or processing error:", error);

      if (uploadedDocumentId !== null) {
        await loadDocuments(userId);
      }

      setNotice(
        error instanceof Error ? error.message : "Upload or processing failed.",
      );
    } finally {
      setUploading(false);
      setUploadStage("");
    }
  }

  // ------------------------------------------------
  // REAL RAG CHAT INTEGRATION
  // ------------------------------------------------

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const question = input.trim();

    if (!question || chatLoading) return;

    if (!userId) {
      setNotice("Your session is not ready. Please refresh the page.");
      return;
    }

    const userMessage: ChatMessage = {
      id: Date.now(),
      role: "user",
      content: question,
    };

    setMessages((current) => [...current, userMessage]);
    setInput("");
    setChatLoading(true);
    setNotice("");

    try {
      const requestBody = {
        question,
        document_id: selectedDocument ? String(selectedDocument.id) : null,
        top_k: 5,
      };

      const response = await fetch(
        `${API_BASE_URL}/api/chat/ask?user_id=${userId}`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(requestBody),
        },
      );

      if (!response.ok) {
        throw new Error(await getErrorMessage(response));
      }

      const data: ChatApiResponse = await response.json();

      const assistantMessage: ChatMessage = {
        id: Date.now() + 1,
        role: "assistant",
        content: data.answer || "The AI returned an empty response.",
        sources: Array.isArray(data.sources) ? data.sources : [],
        retrievedChunks: data.retrieved_chunks ?? 0,
        model: data.model,
      };

      setMessages((current) => [...current, assistantMessage]);
    } catch (error) {
      console.error("Chat API error:", error);

      const errorMessage =
        error instanceof Error
          ? error.message
          : "Something went wrong while contacting the AI backend.";

      setMessages((current) => [
        ...current,
        {
          id: Date.now() + 1,
          role: "assistant",
          content: `I couldn't process your question. ${errorMessage}`,
          isError: true,
        },
      ]);
    } finally {
      setChatLoading(false);
    }
  }

  // ------------------------------------------------
  // CHAT HELPERS
  // ------------------------------------------------

  function selectSuggestion(prompt: string) {
    setInput(prompt);
  }

  function startNewConversation() {
    setMessages([]);
    setInput("");
    setNotice("");
    setSelectedDocument(null);
    setActiveNav("Workspace");
  }

  // ------------------------------------------------
  // DOCUMENT STATUS STYLE
  // ------------------------------------------------

  function getStatusStyle(status: string) {
    switch (status.toLowerCase()) {
      case "completed":
        return "bg-emerald-100 text-emerald-700";
      case "failed":
        return "bg-rose-100 text-rose-700";
      case "processing":
        return "bg-blue-100 text-blue-700";
      default:
        return "bg-amber-100 text-amber-700";
    }
  }

  // ------------------------------------------------
  // UI
  // ------------------------------------------------

  return (
    <main className="flex h-screen min-h-[650px] overflow-hidden bg-[#f8f9fc] text-slate-800">
      {/* MOBILE OVERLAY */}

      {sidebarOpen && (
        <button
          aria-label="Close navigation"
          onClick={() => setSidebarOpen(false)}
          className="fixed inset-0 z-30 bg-slate-950/40 lg:hidden"
        />
      )}

      {/* SIDEBAR */}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-[270px] flex-col border-r border-white/10 bg-[#111827] text-slate-300 transition-transform duration-300 lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-[76px] items-center justify-between border-b border-white/[0.07] px-5">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-violet-500 to-indigo-600 shadow-lg shadow-violet-950/30">
              <BrainCircuit size={23} className="text-white" />
            </div>

            <div>
              <p className="text-[16px] font-semibold tracking-tight text-white">
                DocuMind<span className="text-violet-400"> AI</span>
              </p>
              <p className="text-[10px] font-medium tracking-[0.18em] text-slate-500">
                KNOWLEDGE WORKSPACE
              </p>
            </div>
          </div>

          <button
            onClick={() => setSidebarOpen(false)}
            className="rounded-lg p-2 text-slate-400 hover:bg-white/10 lg:hidden"
            aria-label="Close sidebar"
          >
            <X size={18} />
          </button>
        </div>

        <div className="px-4 pt-5">
          <button
            onClick={() => {
              startNewConversation();
              setSidebarOpen(false);
            }}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-violet-600 px-4 py-3 text-sm font-semibold text-white shadow-lg shadow-violet-950/30 transition hover:bg-violet-500"
          >
            <Plus size={17} />
            New conversation
          </button>
        </div>

        <div className="px-4 pt-7">
          <p className="mb-3 px-2 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
            Workspace
          </p>

          {[
            { label: "Workspace", icon: LayoutDashboard },
            { label: "All documents", icon: FolderOpen },
            { label: "Conversations", icon: MessageSquare },
          ].map((item) => {
            const Icon = item.icon;
            const active = activeNav === item.label;

            return (
              <button
                key={item.label}
                onClick={() => {
                  setActiveNav(item.label);
                  setSidebarOpen(false);
                }}
                className={`mb-1 flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-[13px] transition ${
                  active
                    ? "bg-white/10 font-medium text-white"
                    : "text-slate-400 hover:bg-white/[0.06] hover:text-slate-200"
                }`}
              >
                <Icon size={17} />
                {item.label}

                {item.label === "All documents" && (
                  <span className="ml-auto rounded-md bg-white/10 px-2 py-0.5 text-[10px] text-slate-300">
                    {documents.length}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {/* LIBRARY */}

        <div className="mt-8 flex-1 overflow-y-auto px-4">
          <div className="mb-3 flex items-center justify-between px-2">
            <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
              Your library
            </p>

            <button
              onClick={() => fileInputRef.current?.click()}
              disabled={uploading}
              className="rounded-md p-1 text-slate-500 transition hover:bg-white/10 hover:text-white disabled:opacity-40"
              aria-label="Add document"
            >
              <Plus size={16} />
            </button>
          </div>

          <div className="space-y-1">
            {documentsLoading ? (
              <p className="px-3 py-4 text-xs text-slate-500">
                Loading your documents...
              </p>
            ) : documentsError ? (
              <div className="px-3 py-4">
                <p className="text-xs leading-5 text-rose-400">
                  {documentsError}
                </p>
                <button
                  onClick={() => userId && loadDocuments(userId)}
                  className="mt-2 text-[11px] text-violet-400 hover:text-violet-300"
                >
                  Try again
                </button>
              </div>
            ) : documents.length === 0 ? (
              <p className="px-3 py-4 text-xs text-slate-500">
                No documents uploaded yet.
              </p>
            ) : (
              documents.map((doc) => (
                <button
                  key={doc.id}
                  onClick={() => {
                    setSelectedDocument(doc);
                    setSidebarOpen(false);
                  }}
                  className={`group flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left transition ${
                    selectedDocument?.id === doc.id
                      ? "bg-violet-500/15 text-white"
                      : "text-slate-400 hover:bg-white/[0.06] hover:text-slate-200"
                  }`}
                >
                  <FileIcon
                    type={doc.type}
                    className={`h-[17px] w-[17px] shrink-0 ${doc.color}`}
                  />

                  <span className="min-w-0 flex-1 truncate text-[12px]">
                    {doc.name}
                  </span>

                  <MoreHorizontal
                    size={15}
                    className="shrink-0 opacity-0 transition group-hover:opacity-100"
                  />
                </button>
              ))
            )}
          </div>

          {uploading && (
            <div className="mt-3 rounded-lg border border-violet-400/20 bg-violet-500/10 p-3">
              <div className="flex items-center gap-2 text-violet-300">
                <LoaderCircle size={14} className="animate-spin" />
                <span className="text-[11px] font-medium">{uploadStage}</span>
              </div>
            </div>
          )}

          <div className="mt-8">
            <p className="mb-3 px-2 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
              Recent conversations
            </p>

            <button
              onClick={() => setMessages([])}
              className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-[12px] text-slate-400 transition hover:bg-white/[0.06] hover:text-slate-200"
            >
              <MessageSquare size={16} />
              Document intelligence overview
            </button>

            <button
              onClick={() => setMessages([])}
              className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-[12px] text-slate-400 transition hover:bg-white/[0.06] hover:text-slate-200"
            >
              <MessageSquare size={16} />
              Understanding RAG pipelines
            </button>
          </div>
        </div>

        {/* PROFILE */}

        <div className="border-t border-white/[0.07] p-4">
          <div className="mb-3 flex items-center gap-3 rounded-xl bg-white/[0.05] p-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-violet-400 to-indigo-500 text-xs font-bold text-white">
              Z
            </div>

            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-white">
                Developer workspace
              </p>
              <p className="text-[10px] text-slate-500">Local environment</p>
            </div>

            <MoreHorizontal size={17} className="text-slate-500" />
          </div>

          <button className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-xs text-slate-400 transition hover:bg-white/[0.06] hover:text-white">
            <Settings2 size={16} />
            Settings
          </button>

          <button className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-xs text-slate-400 transition hover:bg-white/[0.06] hover:text-white">
            <CircleHelp size={16} />
            Help & support
          </button>
        </div>
      </aside>

      {/* MAIN WORKSPACE */}

      <section className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-[76px] shrink-0 items-center justify-between border-b border-slate-200/80 bg-white/90 px-4 sm:px-7">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(true)}
              className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 lg:hidden"
              aria-label="Open navigation"
            >
              <Menu size={20} />
            </button>

            <div>
              <div className="flex items-center gap-2 text-[12px] text-slate-400">
                <span>Workspace</span>
                <span>/</span>
                <span className="font-medium text-slate-700">
                  {selectedDocument
                    ? selectedDocument.name
                    : "New conversation"}
                </span>
              </div>

              <h1 className="mt-1 text-[15px] font-semibold tracking-tight text-slate-800">
                {activeNav}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <div className="hidden items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1.5 sm:flex">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              <span className="text-[11px] font-medium text-emerald-700">
                Local environment
              </span>
            </div>

            <button
              onClick={() => setContextOpen((value) => !value)}
              className="rounded-lg border border-slate-200 p-2 text-slate-500 transition hover:bg-slate-50"
              aria-label="Toggle context panel"
            >
              <PanelRight size={18} />
            </button>

            <button
              onClick={() => userId && loadDocuments(userId)}
              className="rounded-lg border border-slate-200 p-2 text-slate-500 transition hover:bg-slate-50"
              aria-label="Refresh documents"
              title="Refresh documents"
            >
              <RefreshCw size={16} />
            </button>
          </div>
        </header>

        {/* NOTICE */}

        {notice && (
          <div className="flex items-center justify-between border-b border-violet-100 bg-violet-50 px-5 py-2.5 text-xs text-violet-800">
            <span>{notice}</span>
            <button onClick={() => setNotice("")} aria-label="Dismiss notice">
              <X size={15} />
            </button>
          </div>
        )}

        <div className="flex min-h-0 flex-1">
          {/* CHAT AREA */}

          <div className="flex min-w-0 flex-1 flex-col">
            <div className="flex-1 overflow-y-auto px-4 py-7 sm:px-8">
              {!hasMessages ? (
                <div className="mx-auto flex min-h-full w-full max-w-[790px] flex-col justify-center pb-8">
                  <div className="mb-7 flex justify-center">
                    <div className="relative flex h-[70px] w-[70px] items-center justify-center rounded-[22px] border border-violet-100 bg-gradient-to-br from-violet-50 to-indigo-100 shadow-sm">
                      <BrainCircuit size={34} className="text-violet-600" />
                      <span className="absolute -right-1 -top-1 flex h-6 w-6 items-center justify-center rounded-full border-2 border-white bg-violet-600 text-white">
                        <Sparkles size={12} />
                      </span>
                    </div>
                  </div>

                  <div className="text-center">
                    <p className="mb-3 text-[11px] font-semibold uppercase tracking-[0.2em] text-violet-600">
                      Your intelligent knowledge assistant
                    </p>

                    <h2 className="text-[30px] font-semibold leading-tight tracking-[-0.04em] text-slate-900 sm:text-[38px]">
                      Your documents.
                      <br />
                      <span className="bg-gradient-to-r from-violet-600 to-indigo-500 bg-clip-text text-transparent">
                        One intelligent workspace.
                      </span>
                    </h2>

                    <p className="mx-auto mt-4 max-w-[490px] text-[13px] leading-6 text-slate-500 sm:text-sm">
                      Ask questions, explore your knowledge, and discover
                      insights from your documents with AI-powered retrieval.
                    </p>
                  </div>

                  <div className="mt-10 grid grid-cols-1 gap-3 sm:grid-cols-2">
                    {suggestions.map((suggestion) => {
                      const Icon = suggestion.icon;

                      return (
                        <button
                          key={suggestion.title}
                          onClick={() => selectSuggestion(suggestion.prompt)}
                          className="group rounded-2xl border border-slate-200/80 bg-white p-4 text-left shadow-[0_2px_10px_rgba(15,23,42,0.025)] transition duration-200 hover:-translate-y-0.5 hover:border-violet-200 hover:shadow-lg hover:shadow-violet-100/50"
                        >
                          <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-xl bg-violet-50 text-violet-600 transition group-hover:bg-violet-600 group-hover:text-white">
                            <Icon size={18} />
                          </div>

                          <p className="text-[13px] font-semibold text-slate-800">
                            {suggestion.title}
                          </p>

                          <p className="mt-1 text-[11px] leading-5 text-slate-500">
                            {suggestion.description}
                          </p>

                          <div className="mt-3 flex items-center text-[11px] font-medium text-violet-600 opacity-0 transition group-hover:opacity-100">
                            Try this prompt
                            <ArrowRight size={13} className="ml-1" />
                          </div>
                        </button>
                      );
                    })}
                  </div>

                  <div className="mt-8 flex flex-wrap items-center justify-center gap-x-6 gap-y-3 text-[11px] text-slate-400">
                    <span className="flex items-center gap-1.5">
                      <ShieldCheck size={14} className="text-emerald-500" />
                      Your documents stay local
                    </span>
                    <span className="flex items-center gap-1.5">
                      <Zap size={14} className="text-amber-500" />
                      Retrieval-powered answers
                    </span>
                    <span className="flex items-center gap-1.5">
                      <Activity size={14} className="text-violet-500" />
                      Source-aware responses
                    </span>
                  </div>
                </div>
              ) : (
                <div className="mx-auto flex w-full max-w-[790px] flex-col gap-7 pb-8 pt-4">
                  {messages.map((message) => (
                    <div
                      key={message.id}
                      className={`flex gap-3 ${
                        message.role === "user"
                          ? "justify-end"
                          : "justify-start"
                      }`}
                    >
                      {message.role === "assistant" && (
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-violet-100 text-violet-600">
                          <BrainCircuit size={19} />
                        </div>
                      )}

                      <div className="max-w-[85%]">
                        <div
                          className={`rounded-2xl px-4 py-3 text-[13px] leading-6 ${
                            message.role === "user"
                              ? "rounded-br-md bg-violet-600 text-white"
                              : message.isError
                                ? "rounded-tl-md border border-rose-200 bg-rose-50 text-rose-700"
                                : "rounded-tl-md border border-slate-200 bg-white text-slate-600 shadow-sm"
                          }`}
                        >
                          <div className="whitespace-pre-wrap">
                            {message.content}
                          </div>
                        </div>

                        {/* SOURCE CITATIONS */}

                        {message.role === "assistant" &&
                          !message.isError &&
                          message.sources &&
                          message.sources.length > 0 && (
                            <div className="mt-3 rounded-xl border border-slate-200 bg-white p-3 shadow-sm">
                              <div className="mb-2 flex items-center justify-between">
                                <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                                  <BookOpen size={13} />
                                  Retrieved sources
                                </p>

                                <span className="text-[10px] text-slate-400">
                                  {message.retrievedChunks ?? 0} chunks
                                </span>
                              </div>

                              <div className="space-y-2">
                                {message.sources.map((source, index) => (
                                  <div
                                    key={`${source.document_id}-${source.chunk_index}-${index}`}
                                    className="rounded-lg bg-slate-50 px-3 py-2"
                                  >
                                    <div className="flex flex-wrap items-center justify-between gap-2">
                                      <span className="text-[11px] font-medium text-slate-700">
                                        Document #{source.document_id}
                                      </span>

                                      <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-700">
                                        {(source.similarity * 100).toFixed(1)}%
                                        match
                                      </span>
                                    </div>

                                    <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-[10px] text-slate-400">
                                      <span>Chunk {source.chunk_index}</span>

                                      {source.page_number !== null &&
                                        source.page_number !== undefined && (
                                          <span>Page {source.page_number}</span>
                                        )}
                                    </div>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}

                        {message.role === "assistant" &&
                          !message.isError &&
                          message.model && (
                            <div className="mt-2 flex flex-wrap items-center gap-2 px-1 text-[10px] text-slate-400">
                              <span className="flex items-center gap-1">
                                <Sparkles size={11} />
                                {message.model}
                              </span>

                              {message.retrievedChunks === 0 && (
                                <span>
                                  No relevant document chunks were retrieved
                                </span>
                              )}
                            </div>
                          )}
                      </div>

                      {message.role === "user" && (
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-slate-200 text-xs font-bold text-slate-600">
                          Z
                        </div>
                      )}
                    </div>
                  ))}

                  {/* AI THINKING INDICATOR */}

                  {chatLoading && (
                    <div className="flex gap-3">
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-violet-100 text-violet-600">
                        <BrainCircuit size={19} />
                      </div>

                      <div className="flex items-center gap-2 rounded-2xl rounded-tl-md border border-slate-200 bg-white px-4 py-3 text-xs text-slate-500 shadow-sm">
                        <LoaderCircle
                          size={15}
                          className="animate-spin text-violet-600"
                        />
                        Analyzing your documents...
                      </div>
                    </div>
                  )}

                  <div ref={chatEndRef} />

                  <div className="flex justify-center">
                    <button
                      onClick={startNewConversation}
                      disabled={chatLoading}
                      className="flex items-center gap-2 rounded-full border border-slate-200 bg-white px-4 py-2 text-xs text-slate-500 transition hover:bg-slate-50 disabled:opacity-50"
                    >
                      <Plus size={14} />
                      Start a new conversation
                    </button>
                  </div>
                </div>
              )}
            </div>

            {/* COMPOSER */}

            <div className="shrink-0 px-4 pb-5 sm:px-8 sm:pb-7">
              <div className="mx-auto max-w-[790px]">
                <form
                  onSubmit={handleSubmit}
                  className="rounded-2xl border border-slate-200 bg-white p-3 shadow-[0_8px_35px_rgba(15,23,42,0.06)] transition focus-within:border-violet-300 focus-within:shadow-[0_8px_35px_rgba(124,58,237,0.09)]"
                >
                  {selectedDocument && (
                    <div className="mb-2 flex items-center justify-between rounded-lg bg-violet-50 px-3 py-2">
                      <div className="flex min-w-0 items-center gap-2 text-[11px] text-violet-700">
                        <FileText size={14} className="shrink-0" />
                        <span className="truncate">
                          Searching in: {selectedDocument.name}
                        </span>
                      </div>

                      <button
                        type="button"
                        onClick={() => setSelectedDocument(null)}
                        className="ml-2 shrink-0 rounded p-1 text-violet-500 hover:bg-violet-100"
                        aria-label="Clear document filter"
                        title="Search all documents instead"
                      >
                        <X size={14} />
                      </button>
                    </div>
                  )}

                  <textarea
                    value={input}
                    onChange={(event) => setInput(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter" && !event.shiftKey) {
                        event.preventDefault();
                        event.currentTarget.form?.requestSubmit();
                      }
                    }}
                    placeholder="Ask anything about your documents..."
                    rows={2}
                    disabled={chatLoading}
                    className="max-h-36 min-h-[55px] w-full resize-none bg-transparent px-2 py-2 text-[13px] leading-6 text-slate-700 outline-none placeholder:text-slate-400 disabled:opacity-60"
                  />

                  <div className="flex items-center justify-between border-t border-slate-100 pt-2">
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => fileInputRef.current?.click()}
                        disabled={uploading || chatLoading}
                        className="flex items-center gap-2 rounded-lg px-2.5 py-2 text-[11px] font-medium text-slate-500 transition hover:bg-slate-100 hover:text-slate-700 disabled:opacity-50"
                      >
                        {uploading ? (
                          <LoaderCircle size={15} className="animate-spin" />
                        ) : (
                          <FileUp size={15} />
                        )}

                        <span className="hidden sm:inline">
                          {uploading ? "Uploading..." : "Add document"}
                        </span>
                      </button>

                      <span className="hidden text-[10px] text-slate-300 sm:inline">
                        |
                      </span>

                      <span className="hidden items-center gap-1 px-2 text-[10px] text-slate-400 sm:flex">
                        <Sparkles size={12} />
                        AI-powered workspace
                      </span>
                    </div>

                    <button
                      type="submit"
                      disabled={!input.trim() || chatLoading || !userId}
                      className="flex h-9 w-9 items-center justify-center rounded-xl bg-violet-600 text-white shadow-md shadow-violet-200 transition hover:bg-violet-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-400 disabled:shadow-none"
                      aria-label="Send message"
                    >
                      {chatLoading ? (
                        <LoaderCircle size={16} className="animate-spin" />
                      ) : (
                        <Send size={16} />
                      )}
                    </button>
                  </div>
                </form>

                <p className="mt-3 text-center text-[10px] text-slate-400">
                  DocuMind AI can make mistakes. Verify important information
                  against your original documents.
                </p>
              </div>
            </div>
          </div>

          {/* CONTEXT PANEL */}

          {contextOpen && (
            <aside className="hidden w-[285px] shrink-0 flex-col border-l border-slate-200/80 bg-white xl:flex">
              <div className="flex h-[58px] items-center justify-between border-b border-slate-100 px-5">
                <h2 className="text-[12px] font-semibold text-slate-800">
                  Knowledge context
                </h2>

                <button
                  onClick={() => setContextOpen(false)}
                  className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100"
                  aria-label="Close context panel"
                >
                  <X size={15} />
                </button>
              </div>

              <div className="flex-1 overflow-y-auto p-5">
                <div className="rounded-2xl border border-violet-100 bg-gradient-to-br from-violet-50 to-indigo-50/60 p-4">
                  <div className="mb-3 flex items-center justify-between">
                    <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-white text-violet-600 shadow-sm">
                      <BrainCircuit size={19} />
                    </div>

                    <span className="rounded-full bg-emerald-100 px-2.5 py-1 text-[9px] font-semibold text-emerald-700">
                      LOCAL AI
                    </span>
                  </div>

                  <p className="text-[13px] font-semibold text-slate-800">
                    Your knowledge base
                  </p>

                  <p className="mt-1 text-[11px] leading-5 text-slate-500">
                    Your documents are processed into searchable knowledge
                    chunks for contextual answers.
                  </p>

                  <div className="mt-4 grid grid-cols-2 gap-2">
                    <div className="rounded-xl border border-white/80 bg-white/80 p-3">
                      <p className="text-xl font-semibold text-slate-800">
                        {documents.length}
                      </p>
                      <p className="mt-1 text-[10px] text-slate-500">
                        Documents
                      </p>
                    </div>

                    <div className="rounded-xl border border-white/80 bg-white/80 p-3">
                      <p className="text-xl font-semibold text-slate-800">
                        {
                          documents.filter((doc) => doc.status === "completed")
                            .length
                        }
                      </p>
                      <p className="mt-1 text-[10px] text-slate-500">
                        Processed
                      </p>
                    </div>
                  </div>
                </div>

                {/* SELECTED DOCUMENT */}

                <div className="mt-7">
                  <div className="mb-3 flex items-center justify-between">
                    <h3 className="text-[11px] font-semibold text-slate-800">
                      Selected document
                    </h3>

                    <button
                      onClick={() => setSelectedDocument(null)}
                      className="text-[10px] font-medium text-violet-600 hover:text-violet-800"
                    >
                      Clear
                    </button>
                  </div>

                  {selectedDocument ? (
                    <div className="rounded-xl border border-slate-200 p-3">
                      <div className="flex items-start gap-3">
                        <FileIcon
                          type={selectedDocument.type}
                          className={`mt-0.5 h-5 w-5 shrink-0 ${selectedDocument.color}`}
                        />

                        <div className="min-w-0">
                          <p className="break-words text-[11px] font-semibold leading-5 text-slate-700">
                            {selectedDocument.name}
                          </p>

                          <p className="mt-1 text-[10px] text-slate-400">
                            {selectedDocument.size}
                          </p>
                        </div>
                      </div>

                      <div className="mt-3 space-y-2 border-t border-slate-100 pt-3 text-[10px]">
                        <div className="flex items-center justify-between">
                          <span className="text-slate-400">Status</span>

                          <span
                            className={`rounded-full px-2 py-1 font-medium ${getStatusStyle(
                              selectedDocument.status,
                            )}`}
                          >
                            {selectedDocument.status}
                          </span>
                        </div>

                        <div className="flex items-center justify-between text-slate-400">
                          <span>Uploaded</span>
                          <span>{selectedDocument.updated}</span>
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div className="rounded-xl border border-dashed border-slate-200 px-4 py-5 text-center">
                      <FolderOpen
                        size={21}
                        className="mx-auto text-slate-300"
                      />

                      <p className="mt-2 text-[11px] font-medium text-slate-600">
                        No document selected
                      </p>

                      <p className="mt-1 text-[10px] leading-4 text-slate-400">
                        Choose a document from your library to view its details.
                      </p>
                    </div>
                  )}
                </div>

                {/* RAG PIPELINE */}

                <div className="mt-7">
                  <h3 className="mb-3 text-[11px] font-semibold text-slate-800">
                    RAG pipeline
                  </h3>

                  <div className="space-y-3">
                    {[
                      {
                        label: "Document processing",
                        detail: "Extract and chunk text",
                      },
                      {
                        label: "Vector embeddings",
                        detail: "Ollama · nomic-embed-text",
                      },
                      {
                        label: "Semantic retrieval",
                        detail: "ChromaDB · cosine similarity",
                      },
                      {
                        label: "Answer generation",
                        detail: "Ollama · qwen2.5:3b",
                      },
                    ].map((step, index) => (
                      <div key={step.label} className="flex gap-3">
                        <div className="flex flex-col items-center">
                          <div className="flex h-6 w-6 items-center justify-center rounded-full bg-violet-50 text-[10px] font-semibold text-violet-600">
                            {index + 1}
                          </div>

                          {index !== 3 && (
                            <div className="mt-1 h-5 w-px bg-slate-200" />
                          )}
                        </div>

                        <div className="pt-0.5">
                          <p className="text-[11px] font-medium text-slate-700">
                            {step.label}
                          </p>

                          <p className="mt-1 text-[10px] text-slate-400">
                            {step.detail}
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* PRIVACY */}

                <div className="mt-7 rounded-xl bg-slate-50 p-3">
                  <div className="flex items-center gap-2 text-slate-600">
                    <ShieldCheck size={15} className="text-emerald-500" />
                    <span className="text-[11px] font-semibold">
                      Privacy by design
                    </span>
                  </div>

                  <p className="mt-2 text-[10px] leading-5 text-slate-500">
                    This project uses locally hosted AI models and a local
                    vector database in its development setup.
                  </p>
                </div>
              </div>

              <div className="border-t border-slate-100 px-5 py-3">
                <div className="flex items-center justify-between text-[10px] text-slate-400">
                  <span>DocuMind AI</span>
                  <span>Development preview</span>
                </div>
              </div>
            </aside>
          )}
        </div>
      </section>

      {/* HIDDEN FILE INPUT */}

      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,.docx,.txt"
        className="hidden"
        onChange={handleFileSelection}
        disabled={uploading}
      />
    </main>
  );
}
