export type Keyframe = {
    video_id: string
    keyframe_index: number
    timeMs: number
    fps: number
}

export type SearchResult = Keyframe & {
    score: number
    shot_start_frame: number
    shot_end_frame: number
}

export type GroupMode = 'none' | 'video' | 'shot'

export type ResultGroup = {
    key: string
    title: string
    averageScore: number
    frames: SearchResult[]
}
