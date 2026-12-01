export type Evaluation = {
    id: string
    name: string
    status: string
}

export type DresUser = {
    id?: string
    username?: string
    role?: string
}

export type DresSessionInfo = {
    connected: boolean
    user?: DresUser
    evaluations?: Evaluation[]
    selectedEvaluationId?: string | null
    defaultUsername: string
    dresBaseUrl: string
}

export type DresTask = {
    name?: string
    taskGroup?: string
    remaining?: number
    [key: string]: unknown
}

export type DresSubmission =
    | { mode: 'kis'; videoId: string; timeMs: number; evaluationId?: string }
    | { mode: 'qa'; videoId: string; timeMs: number; answer: string; evaluationId?: string }
    | { mode: 'trake'; videoId: string; frameIds: number[]; evaluationId?: string }

export type DresReceipt = {
    accepted: boolean
    pending: boolean
    verdict: string | null
    description: string
    evaluationId: string
    destination: string
    payload: unknown
    task: DresTask | null
}
