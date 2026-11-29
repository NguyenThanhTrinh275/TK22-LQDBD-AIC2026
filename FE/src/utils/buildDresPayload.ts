import type { SubmitCandidate, SubmitMode } from '../types/submission'

export function buildDresPayload(mode: SubmitMode, candidate: SubmitCandidate, answer: string) {
    const { videoId, timeMs } = candidate

    const dresAnswer =
        mode === 'kis'
            ? { mediaItemName: videoId, start: timeMs, end: timeMs }
            : { text: `QA-${answer.trim()}-${videoId}-${timeMs}` }

    return { answerSets: [{ answers: [dresAnswer] }] }
}