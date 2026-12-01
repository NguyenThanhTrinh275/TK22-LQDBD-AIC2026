import { useEffect, useState } from 'react'
import { getShotKeyframesApi } from '../../api/catalog'
import type { Keyframe } from '../../types/result'
import { getKeyframeUrl } from '../../utils/getKeyframeUrl'

type ShotStripProps = {
    videoId: string
    startFrame: number
    endFrame: number
    currentFrame: number
    onPick: (frame: Keyframe) => void
}

// Các keyframe trong cùng shot (hoặc quanh frame đang xem): bấm để tua video tới đó
function ShotStrip({ videoId, startFrame, endFrame, currentFrame, onPick }: ShotStripProps) {
    const [keyframes, setKeyframes] = useState<Keyframe[]>([])

    useEffect(() => {
        getShotKeyframesApi(videoId, startFrame, endFrame)
            .then(setKeyframes)
            .catch(() => setKeyframes([]))
    }, [videoId, startFrame, endFrame])

    if (keyframes.length === 0) return null

    return (
        <div className="shot-strip">
            {keyframes.map((frame) => (
                <button
                    key={frame.keyframe_index}
                    type="button"
                    className={
                        Math.abs(frame.keyframe_index - currentFrame) < frame.fps / 2
                            ? 'shot-thumb active'
                            : 'shot-thumb'
                    }
                    onClick={() => onPick(frame)}
                >
                    <img src={getKeyframeUrl(frame)} alt={`Frame ${frame.keyframe_index}`} loading="lazy" />
                    <span>{frame.keyframe_index}</span>
                </button>
            ))}
        </div>
    )
}

export default ShotStrip
