import { useEffect, useState } from 'react'
import { getVideoKeyframesApi } from '../../api/catalog'
import { errorText } from '../../api/client'
import type { CatalogVideo } from '../../types/catalog'
import type { Keyframe } from '../../types/result'
import { formatTime } from '../../utils/formatTime'
import { getKeyframeUrl } from '../../utils/getKeyframeUrl'
import ResultModal from '../ResultModal/ResultModal'
import './KeyframeGallery.css'

type KeyframeGalleryProps = {
    video: CatalogVideo
}

function KeyframeGallery({ video }: KeyframeGalleryProps) {
    const [keyframes, setKeyframes] = useState<Keyframe[]>([])
    const [isLoading, setIsLoading] = useState(true)
    const [error, setError] = useState('')
    const [frameFilter, setFrameFilter] = useState('')
    const [openedFrame, setOpenedFrame] = useState<Keyframe | null>(null)

    useEffect(() => {
        getVideoKeyframesApi(video.video_id)
            .then(setKeyframes)
            .catch((reason) => setError(errorText(reason)))
            .finally(() => setIsLoading(false))
    }, [video.video_id])

    const visibleKeyframes = keyframes.filter((frame) =>
        String(frame.keyframe_index).includes(frameFilter.trim()),
    )

    function playFromStart() {
        setOpenedFrame({ video_id: video.video_id, keyframe_index: 0, timeMs: 0, fps: video.fps })
    }

    function renderBody() {
        if (isLoading) return <p>Đang tải keyframe...</p>
        if (error) return <p className="search-error">{error}</p>
        if (visibleKeyframes.length === 0) return <p>Không có keyframe nào phù hợp.</p>

        return (
            <div className="keyframe-grid">
                {visibleKeyframes.map((frame) => (
                    <button
                        key={frame.keyframe_index}
                        type="button"
                        className="keyframe-card"
                        onClick={() => setOpenedFrame(frame)}
                    >
                        <img src={getKeyframeUrl(frame)} alt={`Frame ${frame.keyframe_index}`} loading="lazy" />

                        <span className="keyframe-info">
                            <strong>#{frame.keyframe_index}</strong>
                            <span>{formatTime(frame.timeMs)}</span>
                        </span>
                    </button>
                ))}
            </div>
        )
    }

    return (
        <>
            <div className="gallery-toolbar">
                <h2>
                    Video: {video.video_id} · {keyframes.length} keyframe
                </h2>

                <input
                    type="search"
                    className="gallery-filter"
                    value={frameFilter}
                    placeholder="Lọc theo số frame"
                    onChange={(event) => setFrameFilter(event.target.value)}
                />

                <button type="button" className="gallery-play" onClick={playFromStart}>
                    ▶ Phát từ đầu
                </button>
            </div>

            {renderBody()}

            {openedFrame && <ResultModal result={openedFrame} onClose={() => setOpenedFrame(null)} />}
        </>
    )
}

export default KeyframeGallery
