export type SearchMode = 'keyframe' | 'caption' | 'both'

export type FilterLevel = 'frame' | 'video'

export type SearchOptions = {
    models: string[] // rỗng -> BE dùng model mặc định (SigLIP2)
    searchMode: SearchMode
    captionWeight: number
    limit: number
    scoreThreshold: number
    // Bộ lọc hình ảnh không theo thứ tự, mỗi dòng 1 câu
    textFilters: string
    textFilterLevel: FilterLevel
    // Nhiều hành động: mỗi video chỉ giữ chuỗi tốt nhất
    groupByVideo: boolean
}

export const DEFAULT_SEARCH_OPTIONS: SearchOptions = {
    models: [],
    searchMode: 'keyframe',
    captionWeight: 0.5,
    limit: 100,
    scoreThreshold: 0,
    textFilters: '',
    textFilterLevel: 'frame',
    groupByVideo: false,
}
