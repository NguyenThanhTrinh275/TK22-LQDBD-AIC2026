import type { Keyframe } from '../types/result'

export function getVideoUrl(result: Keyframe) {
    return `/video/${result.video_id}.mp4`
}