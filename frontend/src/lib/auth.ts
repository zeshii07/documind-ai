
import { apiRequest } from "./api";

export interface User {
    id: number;
    full_name: string;
    email: string;
    created_at: string;
}

export interface RegisterPayload {
    full_name: string;
    email: string;
    password: string;
}

export interface LoginPayload {
    email: string;
    password: string;
}

export async function registerUser(
    payload: RegisterPayload
): Promise<User> {
    return apiRequest<User>("/api/auth/register", {
        method: "POST",
        json: payload,
    });
}

export async function loginUser(
    payload: LoginPayload
): Promise<User> {
    return apiRequest<User>("/api/auth/login", {
        method: "POST",
        json: payload,
    });
}

export async function getCurrentUser(): Promise<User> {
    return apiRequest<User>("/api/auth/me", {
        method: "GET",
    });
}

export async function logoutUser(): Promise<{ message: string }> {
    return apiRequest<{ message: string }>("/api/auth/logout", {
        method: "POST",
    });
}
