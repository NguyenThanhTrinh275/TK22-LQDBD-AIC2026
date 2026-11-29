import { useState } from 'react'
import { useDres } from '../../context/dresContext'
import { useTrake } from '../../context/trakeContext'
import { formatTime } from '../../utils/formatTime'
import DresGate from '../DresLogin/DresGate'
import './TrakePanel.css'
import { useTaskMode } from '../../context/taskModeContext'

function TrakePanel() {
    const { evaluationId } = useDres()
    const { mode } = useTaskMode()
    const { frames, removeFrame, clearFrames } = useTrake()
    const [isOpen, setIsOpen] = useState(true)
    const [confirmText, setConfirmText] = useState('')
    const [sentText, setSentText] = useState('')

    if (mode !== 'trake' || frames.length === 0) return null

    const videoId = frames[0].videoId
    const frameIds = frames.map((frame) => frame.frameId)
    const preview = `TR-${videoId}-${frameIds.join(',')}`
    const sendKey = `${evaluationId} ${preview}`
    const isConfirming = confirmText === sendKey
    const isSent = sentText === sendKey

    function handleSubmit() {
        if (!isConfirming) {
            setConfirmText(sendKey)
            return
        }

        console.log('Gửi TRAKE (giả lập):', { evaluationId, mode: 'trake', videoId, frameIds })
        setSentText(sendKey)
    }

    function getSubmitLabel() {
        if (isSent) return '✓ Đã nộp (giả lập)'
        if (isConfirming) return 'Bấm lần nữa để xác nhận'
        return 'Nộp TRAKE'
    }

    return (
        <aside className="trake-panel">
            <button type="button" className="trake-title" onClick={() => setIsOpen(!isOpen)}>
                <span>TRAKE ({frames.length} mốc)</span>
                <span>{isOpen ? '▼' : '▲'}</span>
            </button>

            {isOpen && (
                <div className="trake-body">
                    <p>Video: {videoId}</p>

                    <ol className="trake-list">
                        {frames.map((frame) => (
                            <li key={frame.frameId}>
                                <span>
                                    Frame {frame.frameId} · {formatTime(frame.timeMs)}
                                </span>
                                <button type="button" onClick={() => removeFrame(frame.frameId)}>
                                    ✕
                                </button>
                            </li>
                        ))}
                    </ol>

                    <code>{preview}</code>

                    <div className="trake-actions">
                        <button type="button" onClick={clearFrames}>
                            Xóa chuỗi
                        </button>
                        <DresGate>
                            <button
                                type="button"
                                className="trake-submit"
                                disabled={isSent}
                                onClick={handleSubmit}
                            >
                                {getSubmitLabel()}
                            </button>
                        </DresGate>
                    </div>
                </div>
            )}
        </aside>
    )
}

export default TrakePanel