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
    // Thông tin thêm (có khi tìm kèm OCR / lời nói / caption)
    ocr_text?: string
    audio_text?: string
    caption_text?: string
    best_aspect_caption?: string
    translated_query?: string
}

// Kết quả tìm nhiều hành động: 1 chuỗi frame theo thứ tự thời gian trong cùng video
export type SequenceResult = {
    video_id: string
    score: number
    sequence_score: number
    best_sequence_score: number
    all_sequences_count: number
    keyframe_index: number
    fps: number
    timeMs: number
    frames: SearchResult[]
}

export type GroupMode = 'none' | 'video' | 'shot'

export type ResultGroup = {
    key: string
    title: string
    averageScore: number
    frames: SearchResult[]
}
