import type { SearchResult, VideoGroup } from '../types/result'

export function groupByVideo(results: SearchResult[]): VideoGroup[] {
    const framesByVideo = new Map<string, SearchResult[]>()

    for (const result of results) {
        const frames = framesByVideo.get(result.video_id) ?? []
        framesByVideo.set(result.video_id, [...frames, result])
    }

    const groups = Array.from(framesByVideo, ([video_id, frames]) => ({
        video_id,
        averageScore: frames.reduce((sum, frame) => sum + frame.score, 0) / frames.length,
        frames: frames.toSorted((a, b) => a.keyframe_index - b.keyframe_index),
    }))

    return groups.toSorted((a, b) => b.averageScore - a.averageScore)
}