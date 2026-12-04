
const API_BASE_URL =
    process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export class ApiError extends Error {
    status: number;
    detail: string;

    constructor(status: number, detail: string) {
        super(detail);
        this.name = "ApiError";
        this.status = status;
        this.detail = detail;
    }
}

type ApiOptions = RequestInit & {
    json?: unknown;
};

export async function apiRequest<T>(
    endpoint: string,
    options: ApiOptions = {}
): Promise<T> {
    const { json, ...requestOptions } = options;

    const headers = new Headers(requestOptions.headers);

    let body = requestOptions.body;

    if (json !== undefined) {
        headers.set("Content-Type", "application/json");
        body = JSON.stringify(json);
    }

    const response = await fetch(
        `${API_BASE_URL}${endpoint}`,
        {
            ...requestOptions,
            headers,
            body,
            credentials: "include",
            cache: "no-store",
        }
    );

    const contentType = response.headers.get("content-type");

    let responseData: unknown = null;

    if (contentType?.includes("application/json")) {
        responseData = await response.json();
    } else if (response.status !== 204) {
        responseData = await response.text();
    }

    if (!response.ok) {
        let detail = "An unexpected API error occurred.";

        if (
            responseData &&
            typeof responseData === "object" &&
            "detail" in responseData
        ) {
            const value = (responseData as { detail: unknown }).detail;

            detail =
                typeof value === "string"
                    ? value
                    : JSON.stringify(value);
        } else if (typeof responseData === "string" && responseData) {
            detail = responseData;
        }

        throw new ApiError(response.status, detail);
    }

    return responseData as T;
}
