export type SearchResult = {
    video_id: string
    keyframe_index: number
    score: number
    timeMs: number
    fps: number
}

export type VideoGroup = {
    video_id: string
    averageScore: number
    frames: SearchResult[]
}

