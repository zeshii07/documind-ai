"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
  type ChangeEvent,
} from "react";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  Bot,
  Check,
  CheckCircle2,
  ChevronDown,
  File,
  FileText,
  FileUp,
  FolderOpen,
  LayoutDashboard,
  Loader2,
  LogOut,
  MessageSquare,
  Plus,
  RefreshCw,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
  UserRound,
  X,
  Zap,
} from "lucide-react";

import { useAuth } from "@/components/auth-provider";
import { ApiError } from "@/lib/api";
import {
  deleteDocument,
  getDocuments,
  processDocument,
  uploadDocument,
  type DocumentItem,
} from "@/lib/documents";
import {
  askQuestion,
  createConversation,
  deleteConversation,
  getConversation,
  getConversations,
  type ChatResponse,
  type ConversationSummary,
  type PersistedMessage,
} from "@/lib/chat";

type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: ChatResponse["sources"];
  model?: string;
};

const welcomeMessage: ChatMessage = {
  id: "welcome",
  role: "assistant",
  content:
    "Hello! I'm your DocuMind AI assistant. Upload and process a document, then ask me questions about its contents. I'll use your indexed documents to provide grounded answers with source references.",
};

function mapPersistedMessage(message: PersistedMessage): ChatMessage {
  return {
    id: String(message.id),
    role: message.role,
    content: message.content,
    sources: message.sources ?? undefined,
  };
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDate(value: string): string {
  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "Unknown date";

  return new Intl.DateTimeFormat("en", {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(date);
}

function statusLabel(status: string): string {
  const normalized = status.toLowerCase();

  if (normalized === "completed") return "Ready";
  if (normalized === "processing") return "Processing";
  if (normalized === "failed") return "Failed";
  if (normalized === "pending") return "Pending";

  return status || "Uploaded";
}

function StatusPill({ status }: { status: string }) {
  const normalized = status.toLowerCase();

  const styles =
    normalized === "completed"
      ? "border-emerald-500/20 bg-emerald-500/10 text-emerald-300"
      : normalized === "failed"
        ? "border-rose-500/20 bg-rose-500/10 text-rose-300"
        : normalized === "processing"
          ? "border-amber-500/20 bg-amber-500/10 text-amber-300"
          : "border-slate-500/20 bg-slate-500/10 text-slate-300";

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs ${styles}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {statusLabel(status)}
    </span>
  );
}

function FileIcon({ fileType }: { fileType: string }) {
  const normalized = fileType.toLowerCase();

  return (
    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-violet-400/15 bg-violet-500/10 text-violet-300">
      {normalized.includes("pdf") ? (
        <FileText size={19} />
      ) : normalized.includes("doc") ? (
        <File size={19} />
      ) : (
        <FileText size={19} />
      )}
    </div>
  );
}

export default function DashboardPage() {
  const router = useRouter();
  const { user, loading: authLoading, logout } = useAuth();

  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [documentsLoading, setDocumentsLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [processingId, setProcessingId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [pendingDelete, setPendingDelete] = useState<DocumentItem | null>(null);
  const [documentError, setDocumentError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedDocument, setSelectedDocument] = useState<string>("all");
  const [showUserMenu, setShowUserMenu] = useState(false);

  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [conversationsLoading, setConversationsLoading] = useState(true);
  const [creatingConversation, setCreatingConversation] = useState(false);
  const [loadingConversation, setLoadingConversation] = useState(false);
  const [activeConversationId, setActiveConversationId] = useState<
    number | null
  >(null);
  const [pendingDeleteConversation, setPendingDeleteConversation] =
    useState<ConversationSummary | null>(null);
  const [deletingConversationId, setDeletingConversationId] = useState<
    number | null
  >(null);

  const [messages, setMessages] = useState<ChatMessage[]>([welcomeMessage]);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [chatError, setChatError] = useState("");

  const fileInputRef = useRef<HTMLInputElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const loadDocuments = useCallback(async () => {
    setDocumentsLoading(true);
    setDocumentError("");

    try {
      const result = await getDocuments();
      setDocuments(result);
    } catch (error) {
      setDocumentError(
        error instanceof ApiError
          ? error.detail
          : "Unable to load your documents.",
      );
    } finally {
      setDocumentsLoading(false);
    }
  }, []);

  const loadConversationList = useCallback(async () => {
    setConversationsLoading(true);

    try {
      const result = await getConversations();
      setConversations(result);
      return result;
    } catch (error) {
      setChatError(
        error instanceof ApiError
          ? error.detail
          : "Unable to load your conversation history.",
      );
      return [];
    } finally {
      setConversationsLoading(false);
    }
  }, []);

  const openConversation = useCallback(async (conversationId: number) => {
    setLoadingConversation(true);
    setChatError("");

    try {
      const result = await getConversation(conversationId);
      setActiveConversationId(result.id);
      setMessages(
        result.messages.length > 0
          ? result.messages.map(mapPersistedMessage)
          : [welcomeMessage],
      );
      setQuestion("");
    } catch (error) {
      setChatError(
        error instanceof ApiError
          ? error.detail
          : "Unable to open this conversation.",
      );
    } finally {
      setLoadingConversation(false);
    }
  }, []);

  const initializeConversations = useCallback(async () => {
    const result = await loadConversationList();

    if (result.length > 0) {
      await openConversation(result[0].id);
    } else {
      setActiveConversationId(null);
      setMessages([welcomeMessage]);
    }
  }, [loadConversationList, openConversation]);

  useEffect(() => {
    if (!authLoading && !user) {
      router.replace("/login");
      return;
    }

    if (user) {
      void loadDocuments();
      void initializeConversations();
    }
  }, [authLoading, user, router, loadDocuments, initializeConversations]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, asking]);

  const readyDocuments = useMemo(
    () =>
      documents.filter(
        (document) => document.status.toLowerCase() === "completed",
      ),
    [documents],
  );

  const filteredDocuments = useMemo(() => {
    const term = searchTerm.trim().toLowerCase();

    if (!term) return documents;

    return documents.filter((document) =>
      document.filename.toLowerCase().includes(term),
    );
  }, [documents, searchTerm]);

  const selectedDocumentItem = documents.find(
    (document) => String(document.id) === selectedDocument,
  );

  async function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";

    if (!file) return;

    const extension = file.name.split(".").pop()?.toLowerCase();

    if (!["pdf", "docx", "txt"].includes(extension ?? "")) {
      setDocumentError("Only PDF, DOCX, and TXT files are supported.");
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      setDocumentError("The maximum file size is 10 MB.");
      return;
    }

    setUploading(true);
    setDocumentError("");
    setSuccessMessage("");

    try {
      const uploaded = await uploadDocument(file);
      setDocuments((previous) => [uploaded, ...previous]);
      setSuccessMessage(
        `${file.name} uploaded successfully. Process it to make it searchable.`,
      );
    } catch (error) {
      setDocumentError(
        error instanceof ApiError
          ? error.detail
          : "The document could not be uploaded.",
      );
    } finally {
      setUploading(false);
    }
  }

  async function handleProcess(document: DocumentItem) {
    setProcessingId(document.id);
    setDocumentError("");
    setSuccessMessage("");

    try {
      await processDocument(document.id);
      await loadDocuments();
      setSuccessMessage(`${document.filename} has been processed and indexed.`);
    } catch (error) {
      setDocumentError(
        error instanceof ApiError
          ? error.detail
          : "Document processing failed. Please try again.",
      );
      await loadDocuments();
    } finally {
      setProcessingId(null);
    }
  }

  async function handleDeleteConfirmed() {
    if (!pendingDelete || deletingId !== null) return;

    const target = pendingDelete;

    setDeletingId(target.id);
    setDocumentError("");
    setSuccessMessage("");

    try {
      const result = await deleteDocument(target.id);

      setDocuments((previous) =>
        previous.filter((document) => document.id !== target.id),
      );

      if (selectedDocument === String(target.id)) {
        setSelectedDocument("all");
      }

      // Remove citations that point to the deleted document from visible chat history.
      setMessages((previous) =>
        previous.map((message) => {
          if (!message.sources) return message;

          return {
            ...message,
            sources: message.sources.filter(
              (source) => source.document_id !== String(target.id),
            ),
          };
        }),
      );

      setPendingDelete(null);
      setSuccessMessage(
        `${target.filename} was deleted successfully. ${result.deleted_vectors} vector(s) and ${result.deleted_database_chunks} database chunk(s) removed.`,
      );
    } catch (error) {
      setDocumentError(
        error instanceof ApiError
          ? error.detail
          : "The document could not be deleted. Please try again.",
      );
    } finally {
      setDeletingId(null);
    }
  }

  async function handleNewConversation() {
    if (creatingConversation || asking || loadingConversation) return;

    setCreatingConversation(true);
    setChatError("");

    try {
      const conversation = await createConversation();
      setConversations((previous) => [conversation, ...previous]);
      setActiveConversationId(conversation.id);
      setMessages([welcomeMessage]);
      setQuestion("");
      setSelectedDocument("all");
    } catch (error) {
      setChatError(
        error instanceof ApiError
          ? error.detail
          : "Could not create a new conversation.",
      );
    } finally {
      setCreatingConversation(false);
    }
  }

  async function handleDeleteConversationConfirmed() {
    if (!pendingDeleteConversation || deletingConversationId !== null) return;

    const target = pendingDeleteConversation;
    setDeletingConversationId(target.id);
    setChatError("");

    try {
      await deleteConversation(target.id);
      const remaining = conversations.filter(
        (conversation) => conversation.id !== target.id,
      );

      setConversations(remaining);
      setPendingDeleteConversation(null);

      if (activeConversationId === target.id) {
        if (remaining.length > 0) {
          await openConversation(remaining[0].id);
        } else {
          setActiveConversationId(null);
          setMessages([welcomeMessage]);
          setQuestion("");
        }
      }
    } catch (error) {
      setChatError(
        error instanceof ApiError
          ? error.detail
          : "Could not delete this conversation.",
      );
    } finally {
      setDeletingConversationId(null);
    }
  }

  async function handleAsk(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const trimmedQuestion = question.trim();

    if (!trimmedQuestion || asking) return;

    if (documents.length === 0) {
      setChatError("Upload a document before asking questions.");
      return;
    }

    if (readyDocuments.length === 0) {
      setChatError("Process at least one document before starting a chat.");
      return;
    }

    if (
      selectedDocument !== "all" &&
      !readyDocuments.some(
        (document) => String(document.id) === selectedDocument,
      )
    ) {
      setChatError(
        "The selected document is not ready. Process it first or choose all documents.",
      );
      return;
    }

    const userMessage: ChatMessage = {
      id: `${Date.now()}-user`,
      role: "user",
      content: trimmedQuestion,
    };

    setMessages((previous) => [...previous, userMessage]);
    setQuestion("");
    setAsking(true);
    setChatError("");

    try {
      const result = await askQuestion(
        trimmedQuestion,
        selectedDocument === "all" ? null : Number(selectedDocument),
        activeConversationId,
      );

      setActiveConversationId(result.conversation_id);

      setMessages((previous) => [
        ...previous,
        {
          id: `${Date.now()}-assistant`,
          role: "assistant",
          content: result.answer,
          sources: result.sources,
          model: result.model,
        },
      ]);

      // The backend updates the conversation title after its first question.
      try {
        const updatedConversations = await getConversations();
        setConversations(updatedConversations);
      } catch {
        // The saved chat remains available; a history refresh can be retried later.
      }
    } catch (error) {
      setMessages((previous) =>
        previous.filter((message) => message.id !== userMessage.id),
      );
      setChatError(
        error instanceof ApiError
          ? error.detail
          : "The AI assistant could not answer. Please try again.",
      );
    } finally {
      setAsking(false);
    }
  }

  async function handleLogout() {
    try {
      await logout();
    } finally {
      router.replace("/login");
    }
  }

  const isReady = (document: DocumentItem) =>
    document.status.toLowerCase() === "completed";

  if (authLoading || (!user && !authLoading)) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#080B14] text-slate-300">
        <div className="flex items-center gap-3 text-sm">
          <Loader2 size={19} className="animate-spin text-violet-400" />
          Checking your workspace...
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[#080B14] text-slate-100">
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -left-48 -top-48 h-[520px] w-[520px] rounded-full bg-violet-700/10 blur-[150px]" />
        <div className="absolute right-0 top-1/3 h-[420px] w-[420px] rounded-full bg-cyan-600/5 blur-[150px]" />
      </div>

      <div className="relative flex min-h-screen">
        {/* Sidebar */}
        <aside className="hidden w-[250px] shrink-0 flex-col border-r border-white/[0.07] bg-[#0B101B]/90 px-5 py-6 lg:flex">
          <a href="/dashboard" className="flex items-center gap-3 px-2">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-violet-500 to-indigo-600 shadow-lg shadow-violet-900/30">
              <FileText size={21} />
            </div>
            <div>
              <p className="text-[15px] font-semibold tracking-tight">
                DocuMind <span className="text-violet-400">AI</span>
              </p>
              <p className="mt-0.5 text-[10px] uppercase tracking-[0.18em] text-slate-500">
                Knowledge workspace
              </p>
            </div>
          </a>

          <div className="mt-11">
            <p className="mb-3 px-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-600">
              Workspace
            </p>
            <nav className="space-y-1">
              <a
                href="#overview"
                className="flex items-center gap-3 rounded-xl bg-violet-500/10 px-3 py-3 text-sm font-medium text-violet-300"
              >
                <LayoutDashboard size={17} />
                Overview
              </a>
              <a
                href="#documents"
                className="flex items-center gap-3 rounded-xl px-3 py-3 text-sm text-slate-400 transition hover:bg-white/[0.04] hover:text-white"
              >
                <FolderOpen size={17} />
                My documents
                <span className="ml-auto rounded-md bg-white/[0.06] px-2 py-0.5 text-[10px] text-slate-400">
                  {documents.length}
                </span>
              </a>
              <a
                href="#assistant"
                className="flex items-center gap-3 rounded-xl px-3 py-3 text-sm text-slate-400 transition hover:bg-white/[0.04] hover:text-white"
              >
                <MessageSquare size={17} />
                AI assistant
              </a>
            </nav>
          </div>

          <div className="mt-8 flex min-h-0 flex-col">
            <div className="mb-3 flex items-center justify-between px-2">
              <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-600">
                Conversations
              </p>
              <button
                type="button"
                onClick={() => void handleNewConversation()}
                disabled={creatingConversation || asking || loadingConversation}
                title="New conversation"
                aria-label="New conversation"
                className="flex h-7 w-7 items-center justify-center rounded-lg border border-violet-400/20 bg-violet-500/10 text-violet-300 transition hover:bg-violet-500/20 disabled:opacity-50"
              >
                {creatingConversation ? (
                  <Loader2 size={14} className="animate-spin" />
                ) : (
                  <Plus size={15} />
                )}
              </button>
            </div>

            <div className="max-h-[280px] space-y-1 overflow-y-auto pr-1">
              {conversationsLoading ? (
                <div className="flex items-center gap-2 px-3 py-3 text-[11px] text-slate-500">
                  <Loader2 size={13} className="animate-spin" />
                  Loading history...
                </div>
              ) : conversations.length === 0 ? (
                <p className="px-3 py-3 text-[11px] leading-5 text-slate-600">
                  Your saved conversations will appear here.
                </p>
              ) : (
                conversations.map((conversation) => (
                  <div
                    key={conversation.id}
                    className={`group flex items-center gap-1 rounded-lg ${
                      activeConversationId === conversation.id
                        ? "bg-violet-500/10"
                        : "hover:bg-white/[0.04]"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => void openConversation(conversation.id)}
                      disabled={loadingConversation || asking}
                      aria-current={
                        activeConversationId === conversation.id
                          ? "page"
                          : undefined
                      }
                      className={`flex min-w-0 flex-1 items-center gap-2 px-3 py-2.5 text-left text-xs transition disabled:opacity-50 ${
                        activeConversationId === conversation.id
                          ? "text-violet-200"
                          : "text-slate-400 hover:text-slate-200"
                      }`}
                    >
                      <MessageSquare size={14} className="shrink-0" />
                      <span className="min-w-0 flex-1 truncate">
                        {conversation.title}
                      </span>
                      <span className="shrink-0 text-[10px] text-slate-600">
                        {conversation.message_count}
                      </span>
                    </button>
                    <button
                      type="button"
                      onClick={() => setPendingDeleteConversation(conversation)}
                      disabled={
                        deletingConversationId === conversation.id ||
                        asking ||
                        loadingConversation
                      }
                      title={`Delete ${conversation.title}`}
                      aria-label={`Delete ${conversation.title}`}
                      className="mr-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-slate-600 opacity-0 transition hover:bg-rose-500/10 hover:text-rose-300 group-hover:opacity-100 focus:opacity-100 disabled:opacity-50"
                    >
                      <Trash2 size={12} />
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="mt-6 rounded-2xl border border-violet-400/15 bg-gradient-to-br from-violet-500/10 to-indigo-500/[0.04] p-4">
            <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-xl bg-violet-500/15 text-violet-300">
              <Sparkles size={18} />
            </div>
            <p className="text-sm font-medium">Your knowledge, connected</p>
            <p className="mt-2 text-xs leading-5 text-slate-400">
              Ask questions across your processed documents and explore their
              information.
            </p>
            <a
              href="#assistant"
              className="mt-4 inline-flex items-center gap-2 text-xs font-medium text-violet-300 hover:text-violet-200"
            >
              Start a conversation <ArrowRight size={14} />
            </a>
          </div>

          <div className="mt-auto border-t border-white/[0.07] pt-5">
            <div className="flex items-center gap-3 px-2">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-violet-400/20 bg-violet-500/10 text-sm font-semibold text-violet-300">
                {user?.full_name?.charAt(0)?.toUpperCase() || "U"}
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-slate-200">
                  {user?.full_name}
                </p>
                <p className="truncate text-xs text-slate-500">{user?.email}</p>
              </div>
            </div>
            <button
              onClick={handleLogout}
              className="mt-4 flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-slate-400 transition hover:bg-rose-500/10 hover:text-rose-300"
            >
              <LogOut size={16} />
              Sign out
            </button>
          </div>
        </aside>

        {/* Main workspace */}
        <section className="min-w-0 flex-1">
          <header className="sticky top-0 z-20 flex h-[76px] items-center justify-between border-b border-white/[0.07] bg-[#080B14]/85 px-5 backdrop-blur-xl sm:px-8">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-violet-500/10 text-violet-300 lg:hidden">
                <FileText size={19} />
              </div>
              <div>
                <p className="text-sm font-semibold">Workspace overview</p>
                <p className="mt-0.5 text-xs text-slate-500">
                  Your personal document intelligence hub
                </p>
              </div>
            </div>

            <div className="flex items-center gap-3">
              <div className="hidden items-center gap-2 rounded-full border border-emerald-500/15 bg-emerald-500/[0.06] px-3 py-1.5 sm:flex">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                <span className="text-[11px] text-emerald-300">
                  Workspace active
                </span>
              </div>
              <div className="relative">
                <button
                  onClick={() => setShowUserMenu((value) => !value)}
                  className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.03] p-1.5 pr-2.5 transition hover:bg-white/[0.06]"
                >
                  <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-violet-500/15 text-sm font-semibold text-violet-300">
                    {user?.full_name?.charAt(0)?.toUpperCase() || "U"}
                  </span>
                  <ChevronDown size={14} className="text-slate-500" />
                </button>
                {showUserMenu && (
                  <div className="absolute right-0 top-12 z-30 w-56 rounded-xl border border-white/10 bg-[#141B2A] p-2 shadow-2xl">
                    <div className="border-b border-white/[0.07] px-3 py-2">
                      <p className="truncate text-sm font-medium">
                        {user?.full_name}
                      </p>
                      <p className="truncate text-xs text-slate-500">
                        {user?.email}
                      </p>
                    </div>
                    <button
                      onClick={handleLogout}
                      className="mt-1 flex w-full items-center gap-2 rounded-lg px-3 py-2.5 text-left text-sm text-rose-300 hover:bg-rose-500/10"
                    >
                      <LogOut size={15} /> Sign out
                    </button>
                  </div>
                )}
              </div>
            </div>
          </header>

          <div className="mx-auto max-w-[1600px] px-5 py-8 sm:px-8 lg:px-10">
            {/* Welcome */}
            <div
              id="overview"
              className="mb-8 flex flex-col justify-between gap-5 xl:flex-row xl:items-end"
            >
              <div>
                <p className="mb-2 flex items-center gap-2 text-xs font-medium uppercase tracking-[0.16em] text-violet-400">
                  <Sparkles size={14} /> YOUR AI WORKSPACE
                </p>
                <h1 className="text-3xl font-semibold tracking-tight sm:text-[34px]">
                  Good to see you, {user?.full_name?.split(" ")[0] || "there"}.
                </h1>
                <p className="mt-2 max-w-xl text-sm leading-6 text-slate-400">
                  Bring your knowledge together. Upload documents and let AI
                  help you find the answers.
                </p>
              </div>

              <button
                onClick={() => fileInputRef.current?.click()}
                disabled={uploading}
                className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-violet-600 px-5 text-sm font-semibold text-white shadow-lg shadow-violet-950/30 transition hover:bg-violet-500 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {uploading ? (
                  <Loader2 size={17} className="animate-spin" />
                ) : (
                  <Plus size={18} />
                )}
                {uploading ? "Uploading..." : "Upload document"}
              </button>
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.txt"
                className="hidden"
                onChange={handleFileChange}
              />
            </div>

            {/* Alerts */}
            {documentError && (
              <div
                role="alert"
                className="mb-5 flex items-start gap-3 rounded-xl border border-rose-500/20 bg-rose-500/[0.07] px-4 py-3 text-sm text-rose-300"
              >
                <AlertCircle size={17} className="mt-0.5 shrink-0" />
                <span className="flex-1">{documentError}</span>
                <button
                  onClick={() => setDocumentError("")}
                  aria-label="Dismiss error"
                >
                  <X size={16} />
                </button>
              </div>
            )}

            {successMessage && (
              <div
                role="status"
                className="mb-5 flex items-start gap-3 rounded-xl border border-emerald-500/20 bg-emerald-500/[0.07] px-4 py-3 text-sm text-emerald-300"
              >
                <CheckCircle2 size={17} className="mt-0.5 shrink-0" />
                <span className="flex-1">{successMessage}</span>
                <button
                  onClick={() => setSuccessMessage("")}
                  aria-label="Dismiss message"
                >
                  <X size={16} />
                </button>
              </div>
            )}

            {/* Stats */}
            <div className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div className="rounded-2xl border border-white/[0.07] bg-[#101725]/80 p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-400">
                    Total documents
                  </span>
                  <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-violet-500/10 text-violet-300">
                    <FolderOpen size={18} />
                  </span>
                </div>
                <p className="mt-4 text-3xl font-semibold tabular-nums">
                  {documents.length}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Files in your workspace
                </p>
              </div>

              <div className="rounded-2xl border border-white/[0.07] bg-[#101725]/80 p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-400">
                    Processed documents
                  </span>
                  <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500/10 text-emerald-300">
                    <CheckCircle2 size={18} />
                  </span>
                </div>
                <p className="mt-4 text-3xl font-semibold tabular-nums">
                  {readyDocuments.length}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Ready for AI questions
                </p>
              </div>

              <div className="rounded-2xl border border-white/[0.07] bg-[#101725]/80 p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-400">
                    Supported formats
                  </span>
                  <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-cyan-500/10 text-cyan-300">
                    <FileText size={18} />
                  </span>
                </div>
                <p className="mt-4 text-3xl font-semibold">3</p>
                <p className="mt-1 text-xs text-slate-500">PDF · DOCX · TXT</p>
              </div>
            </div>

            {/* Main columns */}
            <div className="grid items-start gap-6 2xl:grid-cols-[minmax(0,1fr)_minmax(420px,0.9fr)]">
              {/* Documents */}
              <section
                id="documents"
                className="min-w-0 overflow-hidden rounded-2xl border border-white/[0.07] bg-[#101725]/80"
              >
                <div className="flex flex-col gap-4 border-b border-white/[0.07] p-5 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-base font-semibold">
                        Your documents
                      </h2>
                      <span className="rounded-md bg-white/[0.06] px-2 py-0.5 text-[10px] text-slate-400">
                        {documents.length}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      Manage your files and prepare them for AI search.
                    </p>
                  </div>
                  <button
                    onClick={() => void loadDocuments()}
                    disabled={documentsLoading}
                    className="inline-flex h-9 items-center justify-center gap-2 self-start rounded-lg border border-white/10 px-3 text-xs text-slate-300 transition hover:bg-white/[0.05] disabled:opacity-50 sm:self-auto"
                  >
                    <RefreshCw
                      size={13}
                      className={documentsLoading ? "animate-spin" : ""}
                    />
                    Refresh
                  </button>
                </div>

                <div className="border-b border-white/[0.07] p-4">
                  <div className="flex items-center gap-2 rounded-xl border border-white/[0.08] bg-[#0B111D] px-3">
                    <Search size={16} className="shrink-0 text-slate-500" />
                    <input
                      value={searchTerm}
                      onChange={(event) => setSearchTerm(event.target.value)}
                      placeholder="Search your documents..."
                      className="h-10 min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-slate-600"
                    />
                    {searchTerm && (
                      <button
                        onClick={() => setSearchTerm("")}
                        aria-label="Clear search"
                      >
                        <X size={14} className="text-slate-500" />
                      </button>
                    )}
                  </div>
                </div>

                <div className="min-h-[340px]">
                  {documentsLoading ? (
                    <div className="flex min-h-[340px] items-center justify-center gap-3 text-sm text-slate-400">
                      <Loader2
                        size={18}
                        className="animate-spin text-violet-400"
                      />
                      Loading your documents...
                    </div>
                  ) : filteredDocuments.length === 0 ? (
                    <div className="flex min-h-[340px] flex-col items-center justify-center px-6 text-center">
                      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl border border-violet-400/15 bg-violet-500/10 text-violet-300">
                        <FileUp size={24} />
                      </div>
                      <h3 className="text-sm font-semibold">
                        {searchTerm
                          ? "No matching documents"
                          : "Your workspace is empty"}
                      </h3>
                      <p className="mt-2 max-w-xs text-xs leading-5 text-slate-500">
                        {searchTerm
                          ? "Try another filename or clear your search."
                          : "Upload a PDF, DOCX, or TXT file to start building your searchable knowledge base."}
                      </p>
                      {!searchTerm && (
                        <button
                          onClick={() => fileInputRef.current?.click()}
                          className="mt-5 inline-flex items-center gap-2 rounded-lg bg-violet-600 px-4 py-2.5 text-xs font-semibold transition hover:bg-violet-500"
                        >
                          <Upload size={15} /> Upload your first document
                        </button>
                      )}
                    </div>
                  ) : (
                    <div className="divide-y divide-white/[0.06]">
                      {filteredDocuments.map((document) => (
                        <div
                          key={document.id}
                          className="flex flex-col gap-3 px-5 py-4 transition hover:bg-white/[0.02] sm:flex-row sm:items-center"
                        >
                          <div className="flex min-w-0 flex-1 items-center gap-3">
                            <FileIcon fileType={document.file_type} />
                            <div className="min-w-0 flex-1">
                              <p
                                className="truncate text-sm font-medium text-slate-200"
                                title={document.filename}
                              >
                                {document.filename}
                              </p>
                              <p className="mt-1 text-[11px] text-slate-500">
                                {formatBytes(document.file_size)} ·{" "}
                                {formatDate(document.created_at)}
                              </p>
                            </div>
                          </div>

                          <div className="flex items-center justify-between gap-3 sm:justify-end">
                            <StatusPill status={document.status} />
                            {isReady(document) ? (
                              <span className="inline-flex items-center gap-1 text-[11px] text-emerald-300">
                                <Check size={13} /> Indexed
                              </span>
                            ) : (
                              <button
                                onClick={() => void handleProcess(document)}
                                disabled={
                                  processingId === document.id ||
                                  document.status.toLowerCase() === "processing"
                                }
                                className="inline-flex h-8 items-center justify-center gap-1.5 rounded-lg border border-violet-400/20 bg-violet-500/10 px-3 text-xs font-medium text-violet-300 transition hover:bg-violet-500/20 disabled:cursor-not-allowed disabled:opacity-50"
                              >
                                {processingId === document.id ? (
                                  <Loader2 size={13} className="animate-spin" />
                                ) : (
                                  <Zap size={13} />
                                )}
                                {processingId === document.id
                                  ? "Processing"
                                  : "Process"}
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => setPendingDelete(document)}
                              disabled={
                                deletingId === document.id ||
                                processingId === document.id ||
                                document.status.toLowerCase() === "processing"
                              }
                              title={`Delete ${document.filename}`}
                              aria-label={`Delete ${document.filename}`}
                              className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-rose-500/20 bg-rose-500/[0.06] text-rose-300 transition hover:bg-rose-500/15 disabled:cursor-not-allowed disabled:opacity-40"
                            >
                              <Trash2 size={14} />
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="flex flex-col gap-2 border-t border-white/[0.07] px-5 py-3 sm:flex-row sm:items-center sm:justify-between">
                  <p className="text-[11px] text-slate-500">
                    Maximum file size: 10 MB
                  </p>
                  <p className="text-[11px] text-slate-500">
                    Files are private to your account
                  </p>
                </div>
              </section>

              {/* AI Assistant */}
              <section
                id="assistant"
                className="flex min-h-[620px] min-w-0 flex-col overflow-hidden rounded-2xl border border-white/[0.07] bg-[#101725]/80"
              >
                <div className="border-b border-white/[0.07] p-3 lg:hidden">
                  <div className="mb-2 flex items-center justify-between">
                    <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
                      Conversation history
                    </p>
                    <button
                      type="button"
                      onClick={() => void handleNewConversation()}
                      disabled={
                        creatingConversation || asking || loadingConversation
                      }
                      className="inline-flex items-center gap-1 rounded-lg border border-violet-400/20 bg-violet-500/10 px-2.5 py-1.5 text-[10px] font-medium text-violet-300 disabled:opacity-50"
                    >
                      {creatingConversation ? (
                        <Loader2 size={12} className="animate-spin" />
                      ) : (
                        <Plus size={12} />
                      )}
                      New chat
                    </button>
                  </div>
                  <div className="flex gap-2 overflow-x-auto pb-1">
                    {conversations.map((conversation) => (
                      <div
                        key={conversation.id}
                        className={`flex shrink-0 items-center gap-1 rounded-lg border ${
                          activeConversationId === conversation.id
                            ? "border-violet-400/30 bg-violet-500/10"
                            : "border-white/[0.07] bg-white/[0.02]"
                        }`}
                      >
                        <button
                          type="button"
                          onClick={() => void openConversation(conversation.id)}
                          disabled={loadingConversation || asking}
                          className="max-w-[150px] truncate px-2.5 py-2 text-[10px] text-slate-300 disabled:opacity-50"
                        >
                          {conversation.title}
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            setPendingDeleteConversation(conversation)
                          }
                          aria-label={`Delete ${conversation.title}`}
                          disabled={asking || loadingConversation}
                          className="px-2 py-2 text-slate-500 hover:text-rose-300 disabled:opacity-40"
                        >
                          <Trash2 size={11} />
                        </button>
                      </div>
                    ))}
                    {conversations.length === 0 && (
                      <p className="py-2 text-[10px] text-slate-600">
                        No saved conversations yet.
                      </p>
                    )}
                  </div>
                </div>

                <div className="flex items-center justify-between border-b border-white/[0.07] p-5">
                  <div className="flex items-center gap-3">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-violet-500/20 to-cyan-500/10 text-violet-300">
                      <Bot size={21} />
                    </div>
                    <div>
                      <h2 className="text-sm font-semibold">
                        DocuMind Assistant
                      </h2>
                      <p className="mt-1 flex items-center gap-1.5 text-[11px] text-emerald-300">
                        <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                        Ready to help
                      </p>
                    </div>
                  </div>
                  <span className="rounded-lg border border-violet-400/15 bg-violet-500/10 px-2.5 py-1.5 text-[10px] text-violet-300">
                    RAG enabled
                  </span>
                </div>

                <div className="border-b border-white/[0.07] px-5 py-3">
                  <label
                    htmlFor="documentScope"
                    className="mb-2 block text-[11px] font-medium text-slate-400"
                  >
                    Search scope
                  </label>
                  <select
                    id="documentScope"
                    value={selectedDocument}
                    onChange={(event) =>
                      setSelectedDocument(event.target.value)
                    }
                    className="h-10 w-full rounded-lg border border-white/[0.08] bg-[#0B111D] px-3 text-xs text-slate-200 outline-none transition focus:border-violet-500"
                  >
                    <option value="all">All processed documents</option>
                    {readyDocuments.map((document) => (
                      <option key={document.id} value={String(document.id)}>
                        {document.filename}
                      </option>
                    ))}
                  </select>
                  {selectedDocumentItem && (
                    <p className="mt-2 truncate text-[10px] text-slate-500">
                      Selected: {selectedDocumentItem.filename}
                    </p>
                  )}
                </div>

                <div className="flex-1 space-y-5 overflow-y-auto px-4 py-5 sm:px-5">
                  {loadingConversation ? (
                    <div className="flex min-h-[220px] items-center justify-center gap-2 text-xs text-slate-400">
                      <Loader2
                        size={16}
                        className="animate-spin text-violet-400"
                      />
                      Loading conversation...
                    </div>
                  ) : (
                    messages.map((message) => (
                      <div
                        key={message.id}
                        className={`flex gap-3 ${message.role === "user" ? "flex-row-reverse" : ""}`}
                      >
                        <div
                          className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-xl ${
                            message.role === "assistant"
                              ? "bg-violet-500/15 text-violet-300"
                              : "bg-slate-700/60 text-slate-200"
                          }`}
                        >
                          {message.role === "assistant" ? (
                            <Bot size={16} />
                          ) : (
                            <UserRound size={16} />
                          )}
                        </div>

                        <div
                          className={`min-w-0 max-w-[88%] ${message.role === "user" ? "text-right" : ""}`}
                        >
                          <p className="mb-1.5 text-[10px] font-medium text-slate-500">
                            {message.role === "assistant"
                              ? "DOCUMIND AI"
                              : "YOU"}
                          </p>
                          <div
                            className={`rounded-2xl px-4 py-3 text-sm leading-6 ${
                              message.role === "assistant"
                                ? "rounded-tl-sm border border-white/[0.06] bg-[#171F30] text-slate-200"
                                : "rounded-tr-sm bg-violet-600 text-white"
                            }`}
                          >
                            <p className="whitespace-pre-wrap break-words">
                              {message.content}
                            </p>
                          </div>

                          {message.sources && message.sources.length > 0 && (
                            <div className="mt-3 rounded-xl border border-white/[0.07] bg-[#0B111D] p-3 text-left">
                              <div className="mb-2 flex items-center gap-2 text-[11px] font-semibold text-slate-300">
                                <FileText
                                  size={13}
                                  className="text-violet-300"
                                />
                                Sources ({message.sources.length})
                              </div>
                              <div className="space-y-2">
                                {message.sources.map((source, index) => {
                                  const sourceDocument = documents.find(
                                    (document) =>
                                      String(document.id) ===
                                      source.document_id,
                                  );

                                  return (
                                    <div
                                      key={`${source.document_id}-${source.page_number}-${index}`}
                                      className="flex items-start justify-between gap-3 rounded-lg bg-white/[0.025] px-3 py-2"
                                    >
                                      <div className="min-w-0">
                                        <p className="truncate text-xs text-slate-300">
                                          {sourceDocument?.filename ||
                                            `Document ${source.document_id}`}
                                        </p>
                                        <p className="mt-1 text-[10px] text-slate-500">
                                          {source.page_number != null
                                            ? `Page ${source.page_number}`
                                            : "Page unavailable"}
                                          {source.chunk_index != null
                                            ? ` · Chunk ${source.chunk_index}`
                                            : ""}
                                        </p>
                                      </div>
                                      <span className="shrink-0 rounded-md bg-emerald-500/10 px-2 py-1 text-[10px] tabular-nums text-emerald-300">
                                        {(source.similarity * 100).toFixed(1)}%
                                      </span>
                                    </div>
                                  );
                                })}
                              </div>
                            </div>
                          )}

                          {message.model && (
                            <p className="mt-2 text-[10px] text-slate-600">
                              Generated with {message.model}
                            </p>
                          )}
                        </div>
                      </div>
                    ))
                  )}

                  {asking && (
                    <div className="flex gap-3">
                      <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-violet-500/15 text-violet-300">
                        <Bot size={16} />
                      </div>
                      <div>
                        <p className="mb-2 text-[10px] font-medium text-slate-500">
                          DOCUMIND AI
                        </p>
                        <div className="flex items-center gap-2 rounded-2xl rounded-tl-sm border border-white/[0.06] bg-[#171F30] px-4 py-3 text-xs text-slate-400">
                          <Loader2
                            size={14}
                            className="animate-spin text-violet-400"
                          />
                          Searching your documents and preparing an answer...
                        </div>
                      </div>
                    </div>
                  )}

                  <div ref={messagesEndRef} />
                </div>

                {chatError && (
                  <div
                    role="alert"
                    className="mx-4 mb-2 flex items-start gap-2 rounded-lg border border-rose-500/20 bg-rose-500/[0.07] px-3 py-2 text-xs text-rose-300 sm:mx-5"
                  >
                    <AlertCircle size={14} className="mt-0.5 shrink-0" />
                    <span className="flex-1">{chatError}</span>
                    <button
                      onClick={() => setChatError("")}
                      aria-label="Dismiss chat error"
                    >
                      <X size={13} />
                    </button>
                  </div>
                )}

                <form
                  onSubmit={handleAsk}
                  className="border-t border-white/[0.07] p-4 sm:p-5"
                >
                  <div className="rounded-xl border border-white/10 bg-[#0B111D] p-2 transition focus-within:border-violet-500/50">
                    <textarea
                      value={question}
                      onChange={(event) => setQuestion(event.target.value)}
                      onKeyDown={(event) => {
                        if (event.key === "Enter" && !event.shiftKey) {
                          event.preventDefault();
                          event.currentTarget.form?.requestSubmit();
                        }
                      }}
                      rows={2}
                      maxLength={5000}
                      placeholder="Ask something about your documents..."
                      className="max-h-32 min-h-[54px] w-full resize-y bg-transparent px-2 py-2 text-sm leading-6 text-slate-200 outline-none placeholder:text-slate-600"
                    />
                    <div className="flex items-center justify-between border-t border-white/[0.06] pt-2">
                      <span className="px-2 text-[10px] text-slate-600">
                        Enter to send · Shift + Enter for a new line
                      </span>
                      <button
                        type="submit"
                        disabled={asking || !question.trim()}
                        aria-label="Send question"
                        className="flex h-9 w-9 items-center justify-center rounded-lg bg-violet-600 text-white transition hover:bg-violet-500 disabled:cursor-not-allowed disabled:opacity-40"
                      >
                        {asking ? (
                          <Loader2 size={16} className="animate-spin" />
                        ) : (
                          <Send size={16} />
                        )}
                      </button>
                    </div>
                  </div>
                  <p className="mt-3 text-center text-[10px] leading-4 text-slate-600">
                    AI responses are generated from retrieved document context.
                    Verify important information against the original files.
                  </p>
                </form>
              </section>
            </div>

            {/* Conversation delete confirmation dialog */}
            {pendingDeleteConversation && (
              <div
                className="fixed inset-0 z-[60] flex items-center justify-center bg-black/70 px-4 py-6 backdrop-blur-sm"
                onMouseDown={(event) => {
                  if (
                    event.target === event.currentTarget &&
                    deletingConversationId === null
                  ) {
                    setPendingDeleteConversation(null);
                  }
                }}
              >
                <div
                  role="dialog"
                  aria-modal="true"
                  aria-labelledby="delete-conversation-title"
                  className="w-full max-w-md rounded-2xl border border-white/10 bg-[#121A29] p-6 shadow-2xl shadow-black/50"
                >
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-rose-500/20 bg-rose-500/10 text-rose-300">
                    <Trash2 size={19} />
                  </div>
                  <h2
                    id="delete-conversation-title"
                    className="mt-5 text-lg font-semibold text-white"
                  >
                    Delete this conversation?
                  </h2>
                  <p className="mt-2 text-sm leading-6 text-slate-400">
                    This will permanently delete{" "}
                    <span className="font-medium text-slate-200">
                      {pendingDeleteConversation.title}
                    </span>{" "}
                    and all its saved messages. This action cannot be undone.
                  </p>
                  <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
                    <button
                      type="button"
                      onClick={() => setPendingDeleteConversation(null)}
                      disabled={deletingConversationId !== null}
                      className="inline-flex h-10 items-center justify-center rounded-xl border border-white/10 px-4 text-sm font-medium text-slate-300 transition hover:bg-white/[0.05] disabled:opacity-50"
                    >
                      Cancel
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDeleteConversationConfirmed()}
                      disabled={
                        deletingConversationId === pendingDeleteConversation.id
                      }
                      className="inline-flex h-10 items-center justify-center gap-2 rounded-xl bg-rose-600 px-4 text-sm font-semibold text-white transition hover:bg-rose-500 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {deletingConversationId ===
                      pendingDeleteConversation.id ? (
                        <>
                          <Loader2 size={15} className="animate-spin" />
                          Deleting...
                        </>
                      ) : (
                        <>
                          <Trash2 size={15} />
                          Delete conversation
                        </>
                      )}
                    </button>
                  </div>
                </div>
              </div>
            )}

            {/* Delete confirmation dialog */}
            {pendingDelete && (
              <div
                className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 px-4 py-6 backdrop-blur-sm"
                onMouseDown={(event) => {
                  if (
                    event.target === event.currentTarget &&
                    deletingId === null
                  ) {
                    setPendingDelete(null);
                  }
                }}
              >
                <div
                  role="dialog"
                  aria-modal="true"
                  aria-labelledby="delete-document-title"
                  aria-describedby="delete-document-description"
                  className="w-full max-w-md rounded-2xl border border-white/10 bg-[#121A29] p-6 shadow-2xl shadow-black/50"
                >
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-rose-500/20 bg-rose-500/10 text-rose-300">
                    <Trash2 size={19} />
                  </div>

                  <h2
                    id="delete-document-title"
                    className="mt-5 text-lg font-semibold text-white"
                  >
                    Delete this document?
                  </h2>

                  <p
                    id="delete-document-description"
                    className="mt-2 text-sm leading-6 text-slate-400"
                  >
                    You are about to permanently delete{" "}
                    <span className="font-medium text-slate-200">
                      {pendingDelete.filename}
                    </span>
                    . Its stored file, processed chunks, and searchable vectors
                    will be removed. This action cannot be undone.
                  </p>

                  <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
                    <button
                      type="button"
                      onClick={() => setPendingDelete(null)}
                      disabled={deletingId !== null}
                      className="inline-flex h-10 items-center justify-center rounded-xl border border-white/10 px-4 text-sm font-medium text-slate-300 transition hover:bg-white/[0.05] disabled:opacity-50"
                    >
                      Cancel
                    </button>

                    <button
                      type="button"
                      onClick={() => void handleDeleteConfirmed()}
                      disabled={deletingId === pendingDelete.id}
                      className="inline-flex h-10 items-center justify-center gap-2 rounded-xl bg-rose-600 px-4 text-sm font-semibold text-white transition hover:bg-rose-500 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {deletingId === pendingDelete.id ? (
                        <>
                          <Loader2 size={15} className="animate-spin" />
                          Deleting...
                        </>
                      ) : (
                        <>
                          <Trash2 size={15} />
                          Delete document
                        </>
                      )}
                    </button>
                  </div>
                </div>
              </div>
            )}

            {/* Footer */}
            <footer className="mt-8 flex flex-col gap-2 border-t border-white/[0.06] py-5 text-[11px] text-slate-600 sm:flex-row sm:items-center sm:justify-between">
              <p>
                © {new Date().getFullYear()} DocuMind AI. Intelligent document
                workspace.
              </p>
              <p className="flex items-center gap-2">
                <ShieldCheck size={13} /> Private workspace · Session protected
              </p>
            </footer>
          </div>
        </section>
      </div>
    </main>
  );
}
