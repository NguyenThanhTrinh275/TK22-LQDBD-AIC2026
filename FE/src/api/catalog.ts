import type { CatalogVideo } from '../types/catalog'
import type { Keyframe } from '../types/result'
import { requestJson } from './client'

export async function getVideosApi() {
    const data = await requestJson<{ videos: CatalogVideo[] }>('/api/videos')
    return data.videos
}

export async function getVideoKeyframesApi(videoId: string) {
    const data = await requestJson<{ keyframes: Keyframe[] }>(
        `/api/video_keyframes/${encodeURIComponent(videoId)}`,
    )
    return data.keyframes
}

export async function getShotKeyframesApi(videoId: string, startFrame: number, endFrame: number) {
    const params = new URLSearchParams({ start_frame: String(startFrame), end_frame: String(endFrame) })
    const data = await requestJson<{ keyframes: Keyframe[] }>(
        `/api/shot_keyframes/${encodeURIComponent(videoId)}?${params}`,
    )
    return data.keyframes
}
