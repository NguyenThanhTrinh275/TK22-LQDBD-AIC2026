import type { CatalogVideo } from '../../types/catalog'
import './VideoList.css'

type VideoListProps = {
    videos: CatalogVideo[]
    selectedId: string
    onSelect: (videoId: string) => void
}

function VideoList({ videos, selectedId, onSelect }: VideoListProps) {
    if (videos.length === 0) {
        return <p className="video-list-empty">Không tìm thấy video nào.</p>
    }

    return (
        <ul className="video-list">
            {videos.map((video) => (
                <li key={video.video_id}>
                    <button
                        type="button"
                        className={video.video_id === selectedId ? 'video-item active' : 'video-item'}
                        onClick={() => onSelect(video.video_id)}
                    >
                        {video.first_keyframe ? (
                            <img
                                className="video-thumb"
                                src={`/keyframes/${video.video_id}/${video.first_keyframe}`}
                                alt=""
                                loading="lazy"
                            />
                        ) : (
                            <span className="video-thumb video-thumb-empty">Không có ảnh</span>
                        )}

                        <span className="video-info">
                            <strong>{video.video_id}</strong>
                            <span>{video.keyframe_count} keyframe</span>
                            <span>{video.fps} FPS</span>
                        </span>
                    </button>
                </li>
            ))}
        </ul>
    )
}

export default VideoList