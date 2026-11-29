import { useState } from 'react'
import { MOCK_KEYFRAMES } from '../../mocks/keyframes'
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
    const [frameFilter, setFrameFilter] = useState('')
    const [openedFrame, setOpenedFrame] = useState<Keyframe | null>(null)

    const keyframes = MOCK_KEYFRAMES.filter((frame) => frame.video_id === video.video_id)
    const visibleKeyframes = keyframes.filter((frame) =>
        String(frame.keyframe_index).includes(frameFilter.trim()),
    )

    function playFromStart() {
        setOpenedFrame({ video_id: video.video_id, keyframe_index: 0, timeMs: 0, fps: video.fps })
    }

    return (
        <>
            <div className="gallery-toolbar">
                <h2>Video: {video.video_id}</h2>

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

            {visibleKeyframes.length === 0 ? (
                <p>Không có keyframe nào phù hợp.</p>
            ) : (
                <div className="keyframe-grid">
                    {visibleKeyframes.map((frame) => (
                        <button
                            key={frame.keyframe_index}
                            type="button"
                            className="keyframe-card"
                            onClick={() => setOpenedFrame(frame)}
                        >
                            <img
                                src={getKeyframeUrl(frame)}
                                alt={`Frame ${frame.keyframe_index}`}
                                loading="lazy"
                            />

                            <span className="keyframe-info">
                                <strong>#{frame.keyframe_index}</strong>
                                <span>{formatTime(frame.timeMs)}</span>
                            </span>
                        </button>
                    ))}
                </div>
            )}

            {openedFrame && (
                <ResultModal result={openedFrame} onClose={() => setOpenedFrame(null)} />
            )}
        </>
    )
}

export default KeyframeGallery