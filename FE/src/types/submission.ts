export type SubmitMode = 'kis' | 'qa'

export type SubmitCandidate = {
    videoId: string
    frameId: number
    timeMs: number
}

export type TaskMode = SubmitMode | 'trake'