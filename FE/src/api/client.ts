export class ApiError extends Error {
    status: number

    constructor(message: string, status: number) {
        super(message)
        this.name = 'ApiError'
        this.status = status
    }
}

function getErrorMessage(data: unknown, status: number) {
    if (data && typeof data === 'object' && 'detail' in data) {
        const detail = (data as { detail: unknown }).detail
        if (typeof detail === 'string') return detail
        // Lỗi kiểm tra dữ liệu của FastAPI: detail là danh sách
        if (Array.isArray(detail)) return detail.map((item) => item.msg ?? String(item)).join('; ')
    }
    if (typeof data === 'string' && data) return data
    return `Lỗi HTTP ${status}`
}

export async function requestJson<T>(url: string, options: RequestInit = {}): Promise<T> {
    let response: Response
    try {
        response = await fetch(url, {
            credentials: 'same-origin',
            ...options,
            headers: { 'Content-Type': 'application/json', ...options.headers },
        })
    } catch {
        throw new ApiError('Không kết nối được tới BE. BE đã chạy chưa?', 0)
    }

    const text = await response.text()
    let data: unknown = null
    if (text) {
        try {
            data = JSON.parse(text)
        } catch {
            data = text
        }
    }

    if (!response.ok) throw new ApiError(getErrorMessage(data, response.status), response.status)
    return data as T
}

export function postJson<T>(url: string, body: unknown = {}) {
    return requestJson<T>(url, { method: 'POST', body: JSON.stringify(body) })
}

export function errorText(reason: unknown) {
    return reason instanceof Error ? reason.message : 'Đã có lỗi xảy ra.'
}
