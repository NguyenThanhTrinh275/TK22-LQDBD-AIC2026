import type { DresReceipt, DresSessionInfo, DresSubmission, DresTask, Evaluation } from '../types/dres'
import { postJson, requestJson } from './client'

export function getDresSessionApi() {
    return requestJson<DresSessionInfo>('/api/dres/session')
}

export function loginDefaultApi() {
    return postJson<DresSessionInfo>('/api/dres/login/default')
}

export function loginApi(username: string, password: string) {
    return postJson<DresSessionInfo>('/api/dres/login', { username, password })
}

export function logoutApi() {
    return postJson<{ status: string }>('/api/dres/logout')
}

export function getEvaluationsApi() {
    return requestJson<{ evaluations: Evaluation[]; selectedEvaluationId: string | null }>(
        '/api/dres/evaluations',
    )
}

export function selectEvaluationApi(evaluationId: string) {
    return postJson<{ selectedEvaluationId: string }>('/api/dres/evaluation', { evaluationId })
}

export async function getCurrentTaskApi(evaluationId: string) {
    const data = await requestJson<{ task: DresTask }>(
        `/api/dres/current-task/${encodeURIComponent(evaluationId)}`,
    )
    return data.task
}

export function submitApi(submission: DresSubmission) {
    return postJson<DresReceipt>('/api/dres/submit', submission)
}

export function describeReceipt(receipt: DresReceipt) {
    if (receipt.pending) return `DRES đã nhận, đang chờ chấm: ${receipt.description}`
    return `${receipt.verdict}: ${receipt.description}`
}
