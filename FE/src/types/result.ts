export type Keyframe = {
    video_id: string
    keyframe_index: number
    timeMs: number
    fps: number
}

export type SearchResult = Keyframe & {
    score: number
}

export type VideoGroup = {
    video_id: string
    averageScore: number
    frames: SearchResult[]
}

