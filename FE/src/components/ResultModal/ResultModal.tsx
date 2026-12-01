import { useRef, useState } from 'react'
import { useTrake } from '../../context/trakeContext'
import { useVideoShortcuts } from '../../hooks/useVideoShortcuts'
import type { SubmitCandidate } from '../../types/submission'
import { formatTime } from '../../utils/formatTime'
import { getKeyframeUrl } from '../../utils/getKeyframeUrl'
import { getVideoUrl } from '../../utils/getVideoUrl'
import SubmitPanel from '../SubmitPanel/SubmitPanel'
import './ResultModal.css'
import type { Keyframe } from '../../types/result'
import { useTaskMode } from '../../context/taskModeContext'
import ShotStrip from './ShotStrip'

// Không rõ shot -> xem các keyframe trong khoảng ± 10 giây quanh frame
const NEARBY_SECONDS = 10

type ResultModalProps = {
    result: Keyframe & { score?: number; shot_start_frame?: number; shot_end_frame?: number }
    onClose: () => void
}

function ResultModal({ result, onClose }: ResultModalProps) {
    const videoRef = useRef<HTMLVideoElement>(null)
    const [currentFrame, setCurrentFrame] = useState(result.keyframe_index)
    const [candidate, setCandidate] = useState<SubmitCandidate | null>(null)
    const { frames, addFrame } = useTrake()
    const { mode } = useTaskMode()

    useVideoShortcuts(videoRef, result.fps, onClose)

    const startSeconds = Math.max(0, result.timeMs / 1000 - 0.5)
    const hasShot = (result.shot_end_frame ?? 0) > (result.shot_start_frame ?? 0)
    const nearby = Math.round(NEARBY_SECONDS * result.fps)
    const stripStart = hasShot ? result.shot_start_frame! : Math.max(0, result.keyframe_index - nearby)
    const stripEnd = hasShot ? result.shot_end_frame! : result.keyframe_index + nearby
    const isTrafficVideo = result.video_id.startsWith('N')
    const isOtherVideo = frames.length > 0 && frames[0].videoId !== result.video_id
    const isAdded = !isOtherVideo && frames.some((frame) => frame.frameId === currentFrame)

    function takeCurrentFrame(): SubmitCandidate | null {
        const video = videoRef.current
        if (!video) return null

        video.pause()
        return {
            videoId: result.video_id,
            frameId: Math.round(video.currentTime * result.fps),
            timeMs: Math.round(video.currentTime * 1000),
        }
    }

    function seekTo(frame: Keyframe) {
        const video = videoRef.current
        if (!video) return
        video.pause()
        video.currentTime = frame.timeMs / 1000
    }

    function handlePickSubmit() {
        setCandidate(takeCurrentFrame())
    }

    function handleAddTrake() {
        const frame = takeCurrentFrame()
        if (frame) addFrame(frame)
    }

    function getTrakeLabel() {
        if (isTrafficVideo) return 'Video N không dùng cho TRAKE'
        if (isOtherVideo) return `TRAKE đang chọn ${frames[0].videoId}`
        if (isAdded) return 'Frame đã có trong TRAKE'
        return '➕ Thêm vào TRAKE'
    }

    return (
        <div className="modal-backdrop" onClick={onClose}>
            <div className="modal-box" onClick={(event) => event.stopPropagation()}>
                <div className="modal-header">
                    <h2>
                        {result.video_id} · Frame {result.keyframe_index}
                    </h2>
                    <button type="button" className="modal-close" onClick={onClose}>
                        ✕
                    </button>
                </div>

                <video
                    ref={videoRef}
                    className="modal-video"
                    src={getVideoUrl(result)}
                    poster={getKeyframeUrl(result)}
                    controls
                    autoPlay
                    onLoadedMetadata={(event) => {
                        event.currentTarget.currentTime = startSeconds
                    }}
                    onTimeUpdate={(event) => {
                        const seconds = event.currentTarget.currentTime
                        setCurrentFrame(Math.round(seconds * result.fps))
                    }}
                />

                <p className="modal-frame">Frame hiện tại: {currentFrame}</p>

                <ShotStrip
                    videoId={result.video_id}
                    startFrame={stripStart}
                    endFrame={stripEnd}
                    currentFrame={currentFrame}
                    onPick={seekTo}
                />

                <div className="modal-actions">
                    {mode === 'trake' ? (
                        <button
                            type="button"
                            className="modal-submit"
                            disabled={isTrafficVideo || isOtherVideo || isAdded}
                            onClick={handleAddTrake}
                        >
                            {getTrakeLabel()}
                        </button>
                    ) : (
                        <button type="button" className="modal-submit" onClick={handlePickSubmit}>
                            📤 Nộp frame này
                        </button>
                    )}
                </div>

                {mode !== 'trake' && candidate && (
                    <SubmitPanel
                        mode={mode}
                        candidate={candidate}
                        onCancel={() => setCandidate(null)}
                    />
                )}

                <p>
                    Thời điểm: {formatTime(result.timeMs)}
                    {result.score !== undefined && ` · Điểm: ${result.score.toFixed(3)}`}
                </p>

                <p className="modal-hint">
                    Space: phát/dừng · ← →: lùi/tiến · giữ Shift: bước lớn hơn · Esc: đóng
                </p>
            </div>
        </div>
    )
}

export default ResultModal