import { useState } from 'react'
import type { SubmitEvent } from 'react'
import VideoList from '../../components/VideoList/VideoList'
import { MOCK_VIDEOS } from '../../mocks/videos'
import './CatalogView.css'
import KeyframeGallery from '../../components/KeyframeGallery/KeyframeGallery'

function CatalogView() {
    const [keyword, setKeyword] = useState('')
    const [selectedId, setSelectedId] = useState('')

    const search = keyword.trim().toUpperCase()
    const filteredVideos = MOCK_VIDEOS.filter((video) => video.video_id.includes(search))
    const selectedVideo = MOCK_VIDEOS.find((video) => video.video_id === selectedId)

    function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
        event.preventDefault()
        if (search === '') return

        const exactMatch = filteredVideos.find((video) => video.video_id === search)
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

                <p className="catalog-count">
                    Hiển thị {filteredVideos.length} / {MOCK_VIDEOS.length} video
                </p>

                <VideoList
                    videos={filteredVideos}
                    selectedId={selectedId}
                    onSelect={setSelectedId}
                />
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