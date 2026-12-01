import { useEffect, useState } from 'react'
import type { SubmitEvent } from 'react'
import { getVideosApi } from '../../api/catalog'
import { errorText } from '../../api/client'
import KeyframeGallery from '../../components/KeyframeGallery/KeyframeGallery'
import VideoList from '../../components/VideoList/VideoList'
import type { CatalogVideo } from '../../types/catalog'
import './CatalogView.css'

function CatalogView() {
    const [videos, setVideos] = useState<CatalogVideo[]>([])
    const [isLoading, setIsLoading] = useState(true)
    const [error, setError] = useState('')
    const [keyword, setKeyword] = useState('')
    const [selectedId, setSelectedId] = useState('')

    useEffect(() => {
        getVideosApi()
            .then(setVideos)
            .catch((reason) => setError(errorText(reason)))
            .finally(() => setIsLoading(false))
    }, [])

    const search = keyword.trim().toUpperCase()
    const filteredVideos = videos.filter((video) => video.video_id.toUpperCase().includes(search))
    const selectedVideo = videos.find((video) => video.video_id === selectedId)

    function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
        event.preventDefault()
        if (search === '') return

        const exactMatch = filteredVideos.find((video) => video.video_id.toUpperCase() === search)
        const match = exactMatch ?? filteredVideos[0]
        if (match) setSelectedId(match.video_id)
    }

    return (
        <div className="catalog-view">
            <aside className="catalog-sidebar">
                <form onSubmit={handleSubmit}>
                    <input
                        type="search"
                        className="catalog-search"
                        value={keyword}
                        placeholder="Tìm mã video, ví dụ L21_V002"
                        onChange={(event) => setKeyword(event.target.value)}
                    />
                </form>

                {error && <p className="search-error">{error}</p>}

                <p className="catalog-count">
                    {isLoading
                        ? 'Đang tải danh sách video...'
                        : `Hiển thị ${filteredVideos.length} / ${videos.length} video`}
                </p>

                <VideoList videos={filteredVideos} selectedId={selectedId} onSelect={setSelectedId} />
            </aside>

            <section className="catalog-content">
                {selectedVideo ? (
                    <KeyframeGallery key={selectedVideo.video_id} video={selectedVideo} />
                ) : (
                    <p>Chọn một video ở danh sách bên trái</p>
                )}
            </section>
        </div>
    )
}

export default CatalogView
