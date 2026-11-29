import type { Keyframe } from '../types/result'

export function getKeyframeUrl(result: Keyframe) {
    return `/keyframes/${result.video_id}/keyframe_${result.keyframe_index}.webp`
}