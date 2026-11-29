import type { ResultGroup, SearchResult } from '../types/result'

function groupResults(
    results: SearchResult[],
    getKey: (result: SearchResult) => string,
    getTitle: (result: SearchResult) => string,
): ResultGroup[] {
    const framesByKey = new Map<string, SearchResult[]>()

    for (const result of results) {
        const key = getKey(result)
        const frames = framesByKey.get(key) ?? []
        framesByKey.set(key, [...frames, result])
    }

    const groups = Array.from(framesByKey, ([key, frames]) => ({
        key,
        title: getTitle(frames[0]),
        averageScore: frames.reduce((sum, frame) => sum + frame.score, 0) / frames.length,
        frames: frames.toSorted((a, b) => a.keyframe_index - b.keyframe_index),
    }))

    return groups.toSorted((a, b) => b.averageScore - a.averageScore)
}

function hasShot(result: SearchResult) {
    return result.shot_end_frame > result.shot_start_frame
}

export function groupByVideo(results: SearchResult[]) {
    return groupResults(
        results,
        (result) => result.video_id,
        (result) => result.video_id,
    )
}

export function groupByShot(results: SearchResult[]) {
    return groupResults(
        results,
        (result) =>
            hasShot(result)
                ? `${result.video_id}_shot_${result.shot_start_frame}`
                : `${result.video_id}_frame_${result.keyframe_index}`,
        (result) =>
            hasShot(result)
                ? `${result.video_id} · shot ${result.shot_start_frame}–${result.shot_end_frame}`
                : `${result.video_id} · không rõ shot`,
    )
}
