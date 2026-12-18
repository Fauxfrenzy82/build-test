"""Render a short original anime-style 3D warrior walk and mux a soundtrack."""
from __future__ import annotations
import argparse
from pathlib import Path

from softframe.audio import write_demo_score
from softframe.three_d import Camera3D, SoftwareRenderer3D, Vec3, create_anime_warrior
from softframe.video import export_video


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="renders/3d-warrior-walk")
    parser.add_argument("--duration", type=float, default=5.0)
    parser.add_argument("--width", type=int, default=480)
    parser.add_argument("--height", type=int, default=270)
    parser.add_argument("--max-bytes", type=int)
    args = parser.parse_args()

    output = Path(args.output)
    character = create_anime_warrior("Kairo")
    camera = Camera3D(position=Vec3(0, 2.65, 10.5), target=Vec3(0, 2.35, 0),
                      fov_degrees=38)
    renderer = SoftwareRenderer3D(args.width, args.height, camera,
                                  background=(27, 34, 55))
    rendered = renderer.render_sequence(character, output, args.duration, 12, 24)
    score = write_demo_score(output / "score.wav", duration=args.duration)
    result = export_video(output / "frames", output / "softframe_3d_walk.mp4",
                          fps=24, audio_path=score, max_bytes=args.max_bytes,
                          loop_audio=True)
    print({"render": rendered, "video": result["video"], "bytes": result["bytes"],
           "audio_included": result["audio_included"]})


if __name__ == "__main__":
    main()
