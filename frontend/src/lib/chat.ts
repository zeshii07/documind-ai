import { apiRequest } from "./api";

export interface ChatSource {
    document_id: string;
    page_number: number | null;
    chunk_index: number | null;
    similarity: number;
}

export interface PersistedMessage {
    id: number;
    role: "user" | "assistant";
    content: string;
    sources: ChatSource[] | null;
    created_at: string;
}

export interface ConversationSummary {
    id: number;
    title: string;
    created_at: string;
    message_count: number;
}

export interface ConversationDetail {
    id: number;
    title: string;
    created_at: string;
    messages: PersistedMessage[];
}

export interface ChatResponse {
    conversation_id: number;
    question: string;
    answer: string;
    sources: ChatSource[];
    retrieved_chunks: number;
    model: string;
}

export interface DeleteConversationResponse {
    message: string;
    conversation_id: number;
    status: string;
}

export async function getConversations(): Promise<ConversationSummary[]> {
    return apiRequest<ConversationSummary[]>("/api/chat/", {
        method: "GET",
    });
}

export async function createConversation(
    title = "New Conversation",
): Promise<ConversationSummary> {
    return apiRequest<ConversationSummary>("/api/chat/", {
        method: "POST",
        json: { title },
    });
}

export async function getConversation(
    conversationId: number,
): Promise<ConversationDetail> {
    return apiRequest<ConversationDetail>(`/api/chat/${conversationId}`, {
        method: "GET",
    });
}

export async function deleteConversation(
    conversationId: number,
): Promise<DeleteConversationResponse> {
    return apiRequest<DeleteConversationResponse>(
        `/api/chat/${conversationId}`,
        {
            method: "DELETE",
        },
    );
}

export async function askQuestion(
    question: string,
    documentId?: number | null,
    conversationId?: number | null,
): Promise<ChatResponse> {
    return apiRequest<ChatResponse>("/api/chat/ask", {
        method: "POST",
        json: {
            question,
            document_id: documentId ? String(documentId) : null,
            conversation_id: conversationId ?? null,
            top_k: 5,
        },
    });
}
