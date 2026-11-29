import type { SearchResult } from '../types/result'

export function getVideoUrl(result: SearchResult) {
    return `/video/${result.video_id}.mp4`
}