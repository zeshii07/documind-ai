
import { apiRequest } from "./api";

export interface DocumentItem {
    id: number;
    user_id: number;
    filename: string;
    file_type: string;
    file_size: number;
    status: string;
    created_at: string;
}

export async function getDocuments(): Promise<DocumentItem[]> {
    return apiRequest<DocumentItem[]>("/api/documents/");
}

export async function uploadDocument(file: File): Promise<DocumentItem> {
    const formData = new FormData();
    formData.append("file", file);

    return apiRequest<DocumentItem>("/api/documents/upload", {
        method: "POST",
        body: formData,
    });
}

export async function processDocument(
    documentId: number
): Promise<unknown> {
    return apiRequest(`/api/documents/${documentId}/process`, {
        method: "POST",
    });
}

export interface DeleteDocumentResponse {
    message: string;
    document_id: number;
    deleted_vectors: number;
    deleted_database_chunks: number;
    file_deleted: boolean;
    status: string;
}

export async function deleteDocument(
    documentId: number
): Promise<DeleteDocumentResponse> {
    return apiRequest<DeleteDocumentResponse>(
        `/api/documents/${documentId}`,
        {
            method: "DELETE",
        }
    );
}
