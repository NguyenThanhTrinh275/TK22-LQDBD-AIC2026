def frame_to_ms(frame_idx: int, fps: float) -> int:
    """Đổi số frame sang mili giây: 1500 frame / 30 fps = 50000 ms."""
    if fps <= 0:
        fps = 25.0
    return max(0, round(frame_idx / fps * 1000))