import type { SearchResult } from '../types/result'

export function getKeyframeUrl(result: SearchResult) {
    return `/keyframes/${result.video_id}/keyframe_${result.keyframe_index}.webp`
}